import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import {
  api,
  formatBytes,
  formatDate,
  formatDateTime,
  type CatalogItem,
  type ClientDocumentItem,
} from "../../api";
import { useSubmit } from "../admin/common";

const ACCEPT =
  ".pdf,.docx,.xlsx,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png," +
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document," +
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

/** Dokumente der Klientenakte mit Dokumentart, Gültig-bis und Wiedervorlage. */
export function DocumentsPanel({
  clientId,
  canEdit,
  canArchive,
}: {
  clientId: string;
  canEdit: boolean;
  canArchive: boolean;
}) {
  const base = `/clients/${encodeURIComponent(clientId)}/documents`;
  const [docs, setDocs] = useState<ClientDocumentItem[] | null>(null);
  const [types, setTypes] = useState<CatalogItem[]>([]);
  const [archived, setArchived] = useState(false);
  const [typeFilter, setTypeFilter] = useState("");
  const [adding, setAdding] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const [form, setForm] = useState({ doc_type_id: "", title: "", description: "", document_date: "", valid_until: "", review_on: "" });

  const reload = useCallback(() => {
    api<ClientDocumentItem[]>(`${base}${archived ? "?include_archived=true" : ""}`).then(setDocs).catch(() => setDocs([]));
  }, [base, archived]);
  useEffect(reload, [reload]);
  useEffect(() => {
    api<CatalogItem[]>("/client-doc-types").then(setTypes).catch(() => {});
  }, []);
  const action = useSubmit(reload);

  const upload = async (e: FormEvent) => {
    e.preventDefault();
    const file = fileInput.current?.files?.[0];
    if (!file) return;
    const data = new FormData();
    data.append("file", file);
    for (const [k, v] of Object.entries(form)) if (v) data.append(k, v);
    const ok = await action.run(() => api(base, { method: "POST", form: data }), `„${form.title}“ wurde hochgeladen.`);
    if (ok) {
      setAdding(false);
      setForm({ doc_type_id: "", title: "", description: "", document_date: "", valid_until: "", review_on: "" });
    }
  };

  const shown = (docs ?? []).filter((d) => !typeFilter || d.doc_type.id === typeFilter);
  const due = (docs ?? []).filter((d) => d.status === "active" && (d.review_due || d.expired));

  return (
    <div>
      {due.length > 0 && (
        <p className="warning" role="status">
          {due.length} Dokument(e) mit fälliger Wiedervorlage oder abgelaufener Gültigkeit.
        </p>
      )}
      <div className="row-between">
        <div className="filter-inline">
          <label htmlFor="doc-type-filter" className="sr-only">
            Dokumentart filtern
          </label>
          <select id="doc-type-filter" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
            <option value="">Alle Dokumentarten</option>
            {types.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
          <label className="checkbox">
            <input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} />
            Archivierte anzeigen
          </label>
        </div>
        {canEdit && !adding && (
          <button type="button" className="small" onClick={() => setAdding(true)}>
            + Dokument hochladen
          </button>
        )}
      </div>

      {adding && (
        <form className="add-contact form-grid" onSubmit={upload}>
          <label htmlFor="cd-file">
            Datei <span className="field-hint">PDF, Word (DOCX), Excel (XLSX), JPG oder PNG – max. 25 MB</span>
          </label>
          <input id="cd-file" ref={fileInput} type="file" accept={ACCEPT} required />
          <label htmlFor="cd-type">Dokumentart</label>
          <select id="cd-type" value={form.doc_type_id} onChange={(e) => setForm({ ...form, doc_type_id: e.target.value })} required>
            <option value="">– bitte wählen –</option>
            {types.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
          <label htmlFor="cd-title">Titel</label>
          <input id="cd-title" maxLength={200} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required placeholder="z. B. Bewilligungsbescheid Eingliederungshilfe 2026" />
          <div className="field-row">
            <div>
              <label htmlFor="cd-date">Datum des Dokuments</label>
              <input id="cd-date" type="date" value={form.document_date} onChange={(e) => setForm({ ...form, document_date: e.target.value })} />
            </div>
            <div>
              <label htmlFor="cd-valid">Gültig bis</label>
              <input id="cd-valid" type="date" value={form.valid_until} onChange={(e) => setForm({ ...form, valid_until: e.target.value })} />
            </div>
            <div>
              <label htmlFor="cd-review">Wiedervorlage am</label>
              <input id="cd-review" type="date" value={form.review_on} onChange={(e) => setForm({ ...form, review_on: e.target.value })} />
            </div>
          </div>
          <label htmlFor="cd-desc">Beschreibung (optional)</label>
          <input id="cd-desc" maxLength={1000} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          <div className="button-row">
            <button type="submit" className="primary" disabled={action.busy}>
              {action.busy ? "Wird geprüft …" : "Hochladen"}
            </button>
            <button type="button" className="small" onClick={() => setAdding(false)}>
              Abbrechen
            </button>
          </div>
        </form>
      )}
      {action.feedback}

      {docs === null && <p role="status">Wird geladen …</p>}
      {docs !== null && shown.length === 0 && <p className="muted">Keine Dokumente.</p>}
      {shown.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Dokument</th>
                <th scope="col">Art</th>
                <th scope="col">Datum</th>
                <th scope="col">Gültig bis / Wiedervorlage</th>
                <th scope="col">
                  <span className="sr-only">Aktionen</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {shown.map((d) => (
                <tr key={d.id} className={d.status === "archived" ? "row-archived" : undefined}>
                  <td>
                    <a href={`/api${base}/${d.id}/file`} download={d.filename}>
                      {d.title}
                    </a>
                    <div className="muted small-text">
                      {d.filename} · {formatBytes(d.size_bytes)} · {formatDateTime(d.uploaded_at)} · {d.uploaded_by_name ?? "–"}
                      {d.scan_status === "not_scanned" && " · nicht auf Schadsoftware geprüft (Entwicklungsmodus)"}
                    </div>
                    {d.description && <div className="small-text">{d.description}</div>}
                    {d.status === "archived" && (
                      <div className="small-text">
                        <span className="badge">archiviert</span> {d.archive_reason}
                      </div>
                    )}
                  </td>
                  <td>{d.doc_type.name}</td>
                  <td>{formatDate(d.document_date)}</td>
                  <td>
                    {d.valid_until && (
                      <div className={d.expired ? "row-error" : undefined}>
                        bis {formatDate(d.valid_until)}
                        {d.expired && " – abgelaufen"}
                      </div>
                    )}
                    {d.review_on && (
                      <div className={d.review_due ? "row-warning" : undefined}>
                        WV {formatDate(d.review_on)}
                        {d.review_due && " – fällig"}
                      </div>
                    )}
                    {!d.valid_until && !d.review_on && "–"}
                  </td>
                  <td className="actions">
                    {canArchive && d.status === "active" && (
                      <button
                        type="button"
                        className="small"
                        disabled={action.busy}
                        aria-label={`„${d.title}“ archivieren`}
                        onClick={() => {
                          const reason = window.prompt(`Grund für das Archivieren von „${d.title}“:`);
                          if (reason && reason.trim().length >= 3)
                            void action.run(
                              () => api(`${base}/${d.id}/archive`, { method: "POST", body: { reason } }),
                              "Dokument archiviert.",
                            );
                        }}
                      >
                        Archivieren
                      </button>
                    )}
                    {canArchive && d.status === "archived" && (
                      <button
                        type="button"
                        className="small"
                        aria-label={`„${d.title}“ wiederherstellen`}
                        onClick={() => action.run(() => api(`${base}/${d.id}/restore`, { method: "POST" }), "Dokument wiederhergestellt.")}
                      >
                        Wiederherstellen
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
