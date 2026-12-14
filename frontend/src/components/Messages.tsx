import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  api,
  ApiError,
  formatDateTime,
  MESSAGE_STATUS_LABELS,
  messageErrorLabel,
  type ClientOverview,
  type MessageBatchItem,
  type MessagePreview,
  type MessageStatus,
  type MessageTarget,
  type MessageTemplateItem,
} from "../api";
import { Section } from "./admin/common";

const PLACEHOLDER = /\{\{(\d+)\}\}/g;

/** Vorlagentext mit den Angaben; leere Angaben bleiben als „…“ sichtbar. */
export function renderTemplate(body: string, params: string[]): string {
  return body.replace(PLACEHOLDER, (_m, n: string) => params[Number(n) - 1]?.trim() || "…");
}

function Counts({ counts }: { counts: Record<MessageStatus, number> }) {
  return (
    <span className="msg-counts">
      {(Object.keys(MESSAGE_STATUS_LABELS) as MessageStatus[])
        .filter((s) => counts[s] > 0)
        .map((s) => (
          <span key={s} className={`msg-status msg-status--${s}`}>
            {counts[s]} {MESSAGE_STATUS_LABELS[s]}
          </span>
        ))}
    </span>
  );
}

/**
 * Mitteilungen per WhatsApp an Klienten und ihre Notfallkontakte (ADR 0006).
 * Empfänger ermittelt der Server aus Zweck, WhatsApp-Freigabe und Zugriff des Absenders.
 */
export function Messages({ enabled, initialClientId }: { enabled: boolean; initialClientId?: string }) {
  const [overview, setOverview] = useState<ClientOverview | null>(null);
  const [templates, setTemplates] = useState<MessageTemplateItem[] | null>(null);
  const [kind, setKind] = useState<"client" | "group">(initialClientId ? "client" : "group");
  const [clientId, setClientId] = useState(initialClientId ?? "");
  const [groupId, setGroupId] = useState("");
  const [templateId, setTemplateId] = useState("");
  const [params, setParams] = useState<string[]>([]);
  const [preview, setPreview] = useState<MessagePreview | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<MessageBatchItem | null>(null);
  const [history, setHistory] = useState<MessageBatchItem[]>([]);
  const [open, setOpen] = useState<MessageBatchItem | null>(null);
  const poll = useRef<number | undefined>(undefined);

  const loadHistory = useCallback(() => {
    api<MessageBatchItem[]>("/messages")
      .then(setHistory)
      .catch(() => {});
  }, []);
  useEffect(() => {
    api<ClientOverview>("/clients/overview")
      .then(setOverview)
      .catch(() => setOverview({ clients: [], groups: [] }));
    api<MessageTemplateItem[]>("/message-templates")
      .then(setTemplates)
      .catch(() => setTemplates([]));
    loadHistory();
    return () => window.clearInterval(poll.current);
  }, [loadHistory]);

  const template = useMemo(() => templates?.find((t) => t.id === templateId) ?? null, [templates, templateId]);
  const target: MessageTarget | null =
    kind === "client" ? (clientId ? { kind, client_id: clientId } : null) : groupId ? { kind, group_id: groupId } : null;

  // Jede Änderung an Ziel oder Vorlage macht die Vorschau ungültig
  const reset = () => {
    setPreview(null);
    setResult(null);
    setError(null);
  };

  const chooseTemplate = (id: string) => {
    setTemplateId(id);
    const t = templates?.find((x) => x.id === id);
    setParams(Array.from({ length: t?.param_count ?? 0 }, () => ""));
    reset();
  };

  const fail = (e: unknown) => setError(e instanceof ApiError ? e.message : "Fehler.");

  const loadPreview = async () => {
    if (!template || !target) return;
    setBusy(true);
    setError(null);
    try {
      const data = await api<MessagePreview>("/messages/preview", {
        method: "POST",
        body: { purpose_id: template.purpose.id, target },
      });
      setPreview(data);
      setSelected(new Set(data.recipients.map((r) => r.key)));
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };

  const send = async () => {
    if (!template || !target || !preview) return;
    const count = selected.size;
    if (!window.confirm(`Mitteilung jetzt an ${count} ${count === 1 ? "Empfänger" : "Empfänger"} senden?\n\n${renderTemplate(template.body, params)}`))
      return;
    setBusy(true);
    setError(null);
    try {
      const batch = await api<MessageBatchItem>("/messages", {
        method: "POST",
        body: { template_id: template.id, params, target, selected: [...selected] },
      });
      setResult(batch);
      setPreview(null);
      loadHistory();
      // Zustellstatus einige Male nachladen
      let rounds = 0;
      window.clearInterval(poll.current);
      poll.current = window.setInterval(() => {
        rounds += 1;
        api<MessageBatchItem>(`/messages/${batch.id}`)
          .then((b) => {
            setResult(b);
            if (b.counts.queued === 0 || rounds >= 10) {
              window.clearInterval(poll.current);
              loadHistory();
            }
          })
          .catch(() => window.clearInterval(poll.current));
      }, 3000);
    } catch (e) {
      fail(e);
    } finally {
      setBusy(false);
    }
  };

  const paramsComplete = params.every((p) => p.trim().length > 0);
  const toggle = (key: string) => {
    const next = new Set(selected);
    if (next.has(key)) next.delete(key);
    else next.add(key);
    setSelected(next);
  };

  const recipientsTable = (batch: MessageBatchItem) => (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th scope="col">Klient</th>
            <th scope="col">Empfänger</th>
            <th scope="col">Rufnummer</th>
            <th scope="col">Status</th>
          </tr>
        </thead>
        <tbody>
          {batch.recipients.map((r) => (
            <tr key={`${r.name}-${r.number}`}>
              <td>{r.client_name}</td>
              <td>{r.name}</td>
              <td>{r.number}</td>
              <td>
                <span className={`msg-status msg-status--${r.status}`}>{MESSAGE_STATUS_LABELS[r.status]}</span>
                {r.error_code && <div className="small-text">{messageErrorLabel(r.error_code)}</div>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );

  return (
    <div className="panel">
      <Section id="msg-new" title="Mitteilung senden">
        <p className="muted">
          Mitteilungen gehen per WhatsApp an die Rufnummern, die beim Klienten für den gewählten
          Zweck freigegeben sind – bei „Notfallinfo“ zusätzlich an die Notfallkontakte. Bitte
          keine Angaben über einzelne Klienten in den Text schreiben.
        </p>
        {!enabled && (
          <p className="warning" role="status">
            Der WhatsApp-Versand ist auf diesem Server noch nicht eingerichtet. Empfänger lassen
            sich anzeigen, gesendet wird nichts.
          </p>
        )}

        <div className="form-grid">
          <fieldset>
            <legend>Empfängerkreis</legend>
            <label className="checkbox">
              <input type="radio" name="msg-kind" checked={kind === "group"} onChange={() => (setKind("group"), reset())} />
              An eine Gruppe
            </label>
            <label className="checkbox">
              <input type="radio" name="msg-kind" checked={kind === "client"} onChange={() => (setKind("client"), reset())} />
              An einen einzelnen Klienten
            </label>
          </fieldset>
          {kind === "group" ? (
            <>
              <label htmlFor="msg-group">Gruppe</label>
              <select id="msg-group" value={groupId} onChange={(e) => (setGroupId(e.target.value), reset())}>
                <option value="">– bitte wählen –</option>
                {overview?.groups.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </select>
            </>
          ) : (
            <>
              <label htmlFor="msg-client">Klient</label>
              <select id="msg-client" value={clientId} onChange={(e) => (setClientId(e.target.value), reset())}>
                <option value="">– bitte wählen –</option>
                {overview?.clients.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.last_name}, {c.first_name} ({c.customer_number})
                  </option>
                ))}
              </select>
            </>
          )}

          <label htmlFor="msg-template">
            Vorlage <span className="field-hint">bestimmt den Zweck und damit die Empfänger</span>
          </label>
          <select id="msg-template" value={templateId} onChange={(e) => chooseTemplate(e.target.value)}>
            <option value="">– bitte wählen –</option>
            {templates?.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name} ({t.purpose.name})
              </option>
            ))}
          </select>
          {templates?.length === 0 && (
            <p className="muted">
              Es gibt noch keine Vorlagen. Die Leitung legt sie unter VAMIREO.doku → Kataloge →
              Nachrichtenvorlagen an.
            </p>
          )}

          {template &&
            params.map((value, i) => (
              <div key={i} className="form-grid">
                <label htmlFor={`msg-param-${i}`}>
                  Angabe {i + 1} <span className="field-hint">ersetzt {`{{${i + 1}}}`} im Text</span>
                </label>
                <input
                  id={`msg-param-${i}`}
                  maxLength={500}
                  value={value}
                  onChange={(e) => {
                    const next = [...params];
                    next[i] = e.target.value;
                    setParams(next);
                  }}
                />
              </div>
            ))}
          {template && (
            <div className="msg-bubble" aria-label="Vorschau des Textes">
              {renderTemplate(template.body, params)}
            </div>
          )}

          <div className="button-row">
            <button type="button" className="primary" disabled={busy || !template || !target} onClick={() => void loadPreview()}>
              Empfänger anzeigen
            </button>
          </div>
        </div>

        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}

        {preview && (
          <div className="msg-preview">
            <h3>
              Empfänger – {preview.target_label} ({selected.size} von {preview.recipients.length} ausgewählt)
            </h3>
            {preview.recipients.length === 0 ? (
              <p className="muted">
                Für diesen Zweck ist bei {preview.clients === 1 ? "diesem Klienten" : "diesen Klienten"} keine
                Rufnummer mit WhatsApp-Freigabe hinterlegt.
              </p>
            ) : (
              <ul className="plain msg-recipients">
                {preview.recipients.map((r) => (
                  <li key={r.key}>
                    <label className="checkbox">
                      <input type="checkbox" checked={selected.has(r.key)} onChange={() => toggle(r.key)} />
                      <span>
                        <strong>{r.name}</strong>
                        <span className="muted">
                          {" "}
                          · {r.relation}
                          {r.relation !== "Klient" && ` von ${r.client_name}`} · {r.number}
                        </span>
                      </span>
                    </label>
                  </li>
                ))}
              </ul>
            )}
            {preview.without.length > 0 && (
              <p className="warning" role="status">
                Nicht erreichbar ({preview.without.length}): {preview.without.join(", ")} – keine Rufnummer mit
                diesem Zweck und WhatsApp-Freigabe.
              </p>
            )}
            <div className="button-row">
              <button
                type="button"
                className="primary"
                disabled={busy || !enabled || selected.size === 0 || !paramsComplete}
                onClick={() => void send()}
              >
                {busy ? "Wird gesendet …" : `An ${selected.size} Empfänger senden`}
              </button>
              {!paramsComplete && <span className="muted">Bitte zuerst alle Angaben ausfüllen.</span>}
            </div>
          </div>
        )}

        {result && (
          <div className="msg-preview" role="status">
            <h3>
              Gesendet an {result.target_label} <Counts counts={result.counts} />
            </h3>
            {recipientsTable(result)}
          </div>
        )}
      </Section>

      <Section id="msg-history" title="Meine gesendeten Mitteilungen">
        {history.length === 0 ? (
          <p className="muted">Noch keine Mitteilungen gesendet.</p>
        ) : (
          <ol className="history">
            {history.map((b) => (
              <li key={b.id}>
                <div className="history-head">
                  <strong>{formatDateTime(b.created_at)}</strong> · {b.target_label} · {b.purpose} <Counts counts={b.counts} />
                </div>
                <div className="msg-bubble msg-bubble--small">{b.body}</div>
                <button
                  type="button"
                  className="link"
                  aria-expanded={open?.id === b.id}
                  onClick={() =>
                    open?.id === b.id
                      ? setOpen(null)
                      : api<MessageBatchItem>(`/messages/${b.id}`)
                          .then(setOpen)
                          .catch(() => {})
                  }
                >
                  {open?.id === b.id ? "Empfänger ausblenden" : `Empfänger anzeigen (${b.total})`}
                </button>
                {open?.id === b.id && recipientsTable(open)}
              </li>
            ))}
          </ol>
        )}
      </Section>
    </div>
  );
}
