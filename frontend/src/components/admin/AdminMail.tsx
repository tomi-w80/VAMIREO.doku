import { useCallback, useEffect, useState } from "react";
import { api, ApiError, formatDateTime } from "../../api";
import { Section, useSubmit } from "./common";

type Job = {
  id: string;
  kind: string;
  status: string;
  reason: string | null;
  attempts: number;
  created_at: string;
  next_attempt_at: string | null;
  sent_at: string | null;
  finished_at: string | null;
  last_error_category: string | null;
  last_error_at: string | null;
  error_text: string | null;
};

type Overview = {
  enabled: boolean;
  worker_seen: string | null;
  counts: Record<string, number>;
  total: number;
  items: Job[];
};

export const KIND_LABELS: Record<string, string> = {
  version_notice: "Hinweis auf neue Version",
};

export const STATUS_LABELS: Record<string, string> = {
  pending: "wartet",
  sending: "wird gesendet",
  sent: "gesendet",
  suppressed: "unterdrückt",
  skipped: "übersprungen",
  failed: "fehlgeschlagen",
  review: "zur Prüfung",
  discarded: "verworfen",
};

const REASON_LABELS: Record<string, string> = {
  no_access: "Konto nicht mehr aktiv",
  not_recipient: "Konto erhält diese Nachricht nicht mehr",
  gone: "Konto nicht mehr vorhanden",
  no_address: "keine E-Mail-Adresse hinterlegt",
};

const LIMIT = 50;
/** Ohne Lebenszeichen seit dieser Zeit gilt der Worker als nicht laufend. */
const WORKER_STALE_MS = 10 * 60 * 1000;

/** Übersicht der E-Mail-Warteschlange (HL-103) – nur Metadaten, nur Systemadministration. */
export function AdminMail() {
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    const p = new URLSearchParams({ limit: String(LIMIT), offset: String(offset) });
    if (status) p.set("status", status);
    setError(null);
    api<Overview>(`/admin/mail/jobs?${p}`)
      .then(setData)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Die Übersicht konnte nicht geladen werden."));
  }, [status, offset]);
  useEffect(load, [load]);
  const decide = useSubmit(load);

  const workerOk = data?.worker_seen && Date.now() - new Date(data.worker_seen).getTime() < WORKER_STALE_MS;
  const review = data?.counts["review"] ?? 0;

  return (
    <Section id="adm-mail-jobs" title="E-Mail-Versand">
      <p>
        E-Mails aus der Warteschlange (z. B. der Hinweis auf eine neue Version) verschickt der Worker-Dienst. Hier
        stehen nur Art, Zustand, Versuche und Zeitpunkte – keine Namen, Adressen oder Inhalte.
      </p>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {data && (
        <dl className="facts">
          <dt>E-Mail-Versand</dt>
          <dd>{data.enabled ? "eingeschaltet" : "ausgeschaltet – es entstehen keine Aufträge"}</dd>
          <dt>Worker-Dienst</dt>
          <dd>
            {data.worker_seen
              ? `${workerOk ? "läuft" : "kein Lebenszeichen"} – letzter Lauf ${formatDateTime(data.worker_seen)}`
              : "noch nie gelaufen"}
            {data.worker_seen && !workerOk && " (Dienst „worker“ prüfen, siehe Betriebshandbuch)"}
          </dd>
          <dt>Zur Prüfung</dt>
          <dd>{review}</dd>
        </dl>
      )}
      {review > 0 && (
        <p className="muted">
          „Zur Prüfung“: Der Versand wurde begonnen, aber nicht abgeschlossen (z. B. Neustart während des
          Sendens). Ob die E-Mail angekommen ist, ist unklar. Entscheiden Sie: erneut senden oder verwerfen.
        </p>
      )}
      <form className="filter-row" aria-label="Versandaufträge filtern" onSubmit={(e) => e.preventDefault()}>
        <label htmlFor="mail-status">Zustand</label>
        <select
          id="mail-status"
          value={status}
          onChange={(e) => {
            setOffset(0);
            setStatus(e.target.value);
          }}
        >
          <option value="">Alle</option>
          {Object.entries(STATUS_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
              {data?.counts[value] ? ` (${data.counts[value]})` : ""}
            </option>
          ))}
        </select>
      </form>
      {decide.feedback}
      {data && data.items.length === 0 && <p className="muted">Keine Versandaufträge.</p>}
      {data && data.items.length > 0 && (
        <div className="table-wrap">
          <table>
            <caption className="sr-only">Versandaufträge</caption>
            <thead>
              <tr>
                <th scope="col">Angelegt</th>
                <th scope="col">Art</th>
                <th scope="col">Zustand</th>
                <th scope="col">Versuche</th>
                <th scope="col">Zuletzt</th>
                <th scope="col">Fehler</th>
                <th scope="col">
                  <span className="sr-only">Aktion</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((job) => (
                <tr key={job.id}>
                  <td>{formatDateTime(job.created_at)}</td>
                  <td>{KIND_LABELS[job.kind] ?? job.kind}</td>
                  <td>
                    {STATUS_LABELS[job.status] ?? job.status}
                    {job.reason && <span className="field-hint"> – {REASON_LABELS[job.reason] ?? job.reason}</span>}
                    {job.next_attempt_at && (
                      <span className="field-hint"> – nächster Versuch {formatDateTime(job.next_attempt_at)}</span>
                    )}
                  </td>
                  <td>{job.attempts}</td>
                  <td>{formatDateTime(job.sent_at ?? job.finished_at ?? job.last_error_at)}</td>
                  <td>
                    {job.error_text ? (
                      <>
                        {job.error_text}
                        {job.last_error_at && <span className="field-hint"> ({formatDateTime(job.last_error_at)})</span>}
                      </>
                    ) : (
                      "–"
                    )}
                  </td>
                  <td>
                    {(job.status === "review" || job.status === "failed") && (
                      <div className="button-row">
                        <button
                          type="button"
                          className="small"
                          disabled={decide.busy}
                          onClick={() =>
                            void decide.run(
                              () => api(`/admin/mail/jobs/${job.id}/retry`, { method: "POST" }),
                              "Der Auftrag wird beim nächsten Lauf erneut gesendet.",
                            )
                          }
                        >
                          Erneut senden
                        </button>
                        <button
                          type="button"
                          className="small"
                          disabled={decide.busy}
                          onClick={() =>
                            window.confirm("Diesen Versandauftrag verwerfen? Die E-Mail wird dann nicht gesendet.") &&
                            void decide.run(
                              () => api(`/admin/mail/jobs/${job.id}/discard`, { method: "POST" }),
                              "Auftrag verworfen.",
                            )
                          }
                        >
                          Verwerfen
                        </button>
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && data.total > LIMIT && (
        <div className="button-row">
          <button type="button" className="small" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - LIMIT))}>
            Zurück
          </button>
          <span>
            {offset + 1}–{Math.min(offset + LIMIT, data.total)} von {data.total}
          </span>
          <button
            type="button"
            className="small"
            disabled={offset + LIMIT >= data.total}
            onClick={() => setOffset(offset + LIMIT)}
          >
            Weiter
          </button>
        </div>
      )}
    </Section>
  );
}
