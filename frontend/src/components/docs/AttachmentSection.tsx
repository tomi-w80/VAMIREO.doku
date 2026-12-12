import { useRef } from "react";
import { api, formatBytes, formatDateTime, type DocDetail } from "../../api";
import { Section, useSubmit } from "../admin/common";

const ACCEPT =
  ".pdf,.docx,.xlsx,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png," +
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document," +
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

/** Datei-Anhänge einer Dokumentation (DAT-001 … DAT-003, DOK-011). */
export function AttachmentSection({
  doc,
  onChanged,
}: {
  doc: DocDetail;
  onChanged: (doc: DocDetail) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const action = useSubmit();
  const isDraft = doc.status === "draft";
  const canUpload = doc.permissions.can_edit || doc.permissions.can_addendum;

  const upload = async (files: FileList) => {
    for (const file of Array.from(files)) {
      const data = new FormData();
      data.append("file", file);
      const ok = await action.run(async () => {
        onChanged(
          await api<DocDetail>(`/documentations/${doc.id}/attachments`, { method: "POST", form: data }),
        );
      }, `„${file.name}“ wurde angehängt.`);
      if (!ok) break;
    }
    if (input.current) input.current.value = "";
  };

  return (
    <Section id="dv-attachments" title="Anhänge">
      {doc.attachments.length === 0 && <p className="muted">Keine Dateien angehängt.</p>}
      {doc.attachments.length > 0 && (
        <ul className="attachment-list">
          {doc.attachments.map((a) => (
            <li key={a.id}>
              <a href={`/api/documentations/${doc.id}/attachments/${a.id}`} download={a.filename}>
                {a.filename}
              </a>
              <span className="muted">
                {formatBytes(a.size_bytes)} · {formatDateTime(a.uploaded_at)} · {a.uploaded_by_name ?? "–"}
                {a.after_final && " · nach Abschluss hinzugefügt"}
                {a.scan_status === "not_scanned" && " · nicht auf Schadsoftware geprüft (Entwicklungsmodus)"}
              </span>
              {isDraft && doc.permissions.can_edit && (
                <button
                  type="button"
                  className="small"
                  disabled={action.busy}
                  aria-label={`${a.filename} entfernen`}
                  onClick={() =>
                    window.confirm(`„${a.filename}“ entfernen?`) &&
                    action.run(async () => {
                      onChanged(
                        await api<DocDetail>(`/documentations/${doc.id}/attachments/${a.id}`, {
                          method: "DELETE",
                        }),
                      );
                    }, "Anhang entfernt.")
                  }
                >
                  Entfernen
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      {canUpload && (
        <div className="form-grid">
          <label htmlFor="att-file">
            Datei anhängen
            <span className="field-hint">PDF, Word (DOCX), Excel (XLSX), JPG oder PNG – max. 25 MB</span>
          </label>
          <input
            id="att-file"
            ref={input}
            type="file"
            multiple
            accept={ACCEPT}
            disabled={action.busy}
            onChange={(e) => e.target.files?.length && upload(e.target.files)}
          />
          {!isDraft && (
            <p className="muted">
              Nach dem Abschluss hinzugefügte Dateien werden gekennzeichnet und können nicht mehr
              entfernt werden.
            </p>
          )}
          {action.busy && <p role="status">Datei wird geprüft und hochgeladen …</p>}
        </div>
      )}
      {action.feedback}
    </Section>
  );
}
