import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  api,
  CONSENT_STATE_LABELS,
  formatDate,
  todayIso,
  type ClientDocumentItem,
  type ConsentOverview,
} from "../../api";
import { useSubmit } from "../admin/common";

/** Einwilligungen je Zweck – Pflege gemäß „Rollen & Rechte“ (record.consents.edit, Nr. 24/26). */
export function ConsentsPanel({ clientId, canEdit }: { clientId: string; canEdit: boolean }) {
  const base = `/clients/${encodeURIComponent(clientId)}/consents`;
  const [data, setData] = useState<ConsentOverview | null>(null);
  const [docs, setDocs] = useState<ClientDocumentItem[]>([]);
  const [form, setForm] = useState<{ purpose_id: string; decision: "granted" | "refused"; declared_on: string; given_by: string; valid_until: string; note: string; document_id: string } | null>(null);
  const [showHistory, setShowHistory] = useState(false);
  const reload = useCallback(() => {
    api<ConsentOverview>(base).then(setData).catch(() => {});
  }, [base]);
  useEffect(reload, [reload]);
  const action = useSubmit(reload);

  const openForm = (purposeId: string) => {
    setForm({ purpose_id: purposeId, decision: "granted", declared_on: todayIso(), given_by: "", valid_until: "", note: "", document_id: "" });
    api<ClientDocumentItem[]>(`/clients/${encodeURIComponent(clientId)}/documents`).then(setDocs).catch(() => {});
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!form) return;
    const ok = await action.run(
      () =>
        api(base, {
          method: "POST",
          body: { ...form, valid_until: form.valid_until || null, note: form.note || null, document_id: form.document_id || null },
        }),
      "Erklärung gespeichert.",
    );
    if (ok) setForm(null);
  };

  if (!data) return <p role="status">Wird geladen …</p>;
  return (
    <div>
      <p className="muted">
        Maßgeblich ist jeweils die zuletzt abgegebene Erklärung. Für ein Profilfoto ist eine erteilte
        Einwilligung „Profilfoto“ Voraussetzung.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Zweck</th>
              <th scope="col">Status</th>
              <th scope="col">Erklärung</th>
              <th scope="col">
                <span className="sr-only">Aktionen</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {data.summary.map((s) => (
              <tr key={s.purpose.id}>
                <td>{s.purpose.name}</td>
                <td>
                  <span className={`consent consent--${s.state}`}>{CONSENT_STATE_LABELS[s.state]}</span>
                </td>
                <td className="small-text">
                  {s.current ? (
                    <>
                      {formatDate(s.current.declared_on)} durch {s.current.given_by}
                      {s.current.valid_until && `, befristet bis ${formatDate(s.current.valid_until)}`}
                      {s.current.revoked_on && `, widerrufen am ${formatDate(s.current.revoked_on)}`}
                      {s.current.note && <div className="muted">{s.current.note}</div>}
                    </>
                  ) : (
                    "–"
                  )}
                </td>
                <td className="actions">
                  {canEdit && (
                  <button
                    type="button"
                    className="small"
                    aria-label={`Erklärung erfassen: ${s.purpose.name}`}
                    onClick={() => openForm(s.purpose.id)}
                  >
                    Erklärung erfassen
                  </button>
                  )}
                  {canEdit && s.current && s.state === "granted" && (
                    <button
                      type="button"
                      className="small"
                      disabled={action.busy}
                      aria-label={`Widerruf erfassen: ${s.purpose.name}`}
                      onClick={() => {
                        if (!window.confirm(`Widerruf für „${s.purpose.name}“ mit heutigem Datum erfassen?`)) return;
                        void action.run(
                          () => api(`${base}/${s.current!.id}/revoke`, { method: "POST", body: { revoked_on: todayIso() } }),
                          "Widerruf erfasst.",
                        );
                      }}
                    >
                      Widerruf erfassen
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {form && (
        <form className="add-contact form-grid" onSubmit={submit}>
          <strong>{data.summary.find((s) => s.purpose.id === form.purpose_id)?.purpose.name}</strong>
          <fieldset>
            <legend>Erklärung</legend>
            <label className="checkbox">
              <input type="radio" name="decision" checked={form.decision === "granted"} onChange={() => setForm({ ...form, decision: "granted" })} />
              Einwilligung erteilt
            </label>
            <label className="checkbox">
              <input type="radio" name="decision" checked={form.decision === "refused"} onChange={() => setForm({ ...form, decision: "refused" })} />
              Einwilligung verweigert
            </label>
          </fieldset>
          <div className="field-row">
            <div>
              <label htmlFor="cs-date">Datum der Erklärung</label>
              <input id="cs-date" type="date" max={todayIso()} value={form.declared_on} onChange={(e) => setForm({ ...form, declared_on: e.target.value })} required />
            </div>
            <div>
              <label htmlFor="cs-until">Befristet bis (optional)</label>
              <input id="cs-until" type="date" min={form.declared_on} value={form.valid_until} onChange={(e) => setForm({ ...form, valid_until: e.target.value })} />
            </div>
          </div>
          <label htmlFor="cs-by">Erklärt durch</label>
          <input id="cs-by" maxLength={200} value={form.given_by} onChange={(e) => setForm({ ...form, given_by: e.target.value })} placeholder="z. B. Klientin selbst, gesetzliche Betreuung (Name)" required />
          <label htmlFor="cs-doc">Unterschriebenes Formular (optional, aus „Dokumente“)</label>
          <select id="cs-doc" value={form.document_id} onChange={(e) => setForm({ ...form, document_id: e.target.value })}>
            <option value="">– kein Dokument –</option>
            {docs.map((d) => (
              <option key={d.id} value={d.id}>
                {d.title} ({d.doc_type.name})
              </option>
            ))}
          </select>
          <label htmlFor="cs-note">Notiz (optional)</label>
          <input id="cs-note" maxLength={500} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
          <div className="button-row">
            <button type="submit" className="primary" disabled={action.busy}>
              Speichern
            </button>
            <button type="button" className="small" onClick={() => setForm(null)}>
              Abbrechen
            </button>
          </div>
        </form>
      )}
      {action.feedback}

      {data.history.length > 0 && (
        <>
          <label className="checkbox spaced">
            <input type="checkbox" checked={showHistory} onChange={(e) => setShowHistory(e.target.checked)} />
            Verlauf aller Erklärungen anzeigen ({data.history.length})
          </label>
          {showHistory && (
            <ol className="history">
              {data.history.map((h) => (
                <li key={h.id}>
                  <div className="history-head">
                    <strong>{h.purpose.name}</strong> · {h.decision === "granted" ? "erteilt" : "verweigert"} am {formatDate(h.declared_on)} durch {h.given_by}
                  </div>
                  <div className="muted small-text">
                    erfasst von {h.created_by_name ?? "–"}
                    {h.valid_until && ` · befristet bis ${formatDate(h.valid_until)}`}
                    {h.revoked_on && ` · widerrufen am ${formatDate(h.revoked_on)}`}
                  </div>
                </li>
              ))}
            </ol>
          )}
        </>
      )}
    </div>
  );
}
