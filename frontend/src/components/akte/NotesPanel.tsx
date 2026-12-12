import { useCallback, useEffect, useState } from "react";
import { api, formatDate, type ClientNoteItem } from "../../api";
import { useSubmit } from "../admin/common";

/** Wichtige Hinweise – oben in der Akte, immer sichtbar (KL-005). Keine medizinischen Angaben. */
export function NotesPanel({ clientId, canEdit }: { clientId: string; canEdit: boolean }) {
  const [notes, setNotes] = useState<ClientNoteItem[]>([]);
  const [editing, setEditing] = useState<{ id: string | null; text: string; valid_until: string } | null>(null);
  const base = `/clients/${encodeURIComponent(clientId)}/notes`;
  const reload = useCallback(() => {
    api<ClientNoteItem[]>(base).then(setNotes).catch(() => {});
  }, [base]);
  useEffect(reload, [reload]);
  const action = useSubmit(reload);

  const save = async () => {
    if (!editing) return;
    const body = { text: editing.text, valid_until: editing.valid_until || null };
    const ok = await action.run(
      () => (editing.id ? api(`${base}/${editing.id}`, { method: "PUT", body }) : api(base, { method: "POST", body })),
      "Hinweis gespeichert.",
    );
    if (ok) setEditing(null);
  };

  return (
    <div className="notes-panel" aria-label="Wichtige Hinweise">
      {notes.map((n) =>
        editing?.id === n.id ? null : (
          <div key={n.id} className="note">
            <span className="note-icon" aria-hidden="true">!</span>
            <div className="note-body">
              <div className="pre">{n.text}</div>
              <div className="muted small-text">
                {n.created_by_name ?? "–"}
                {n.valid_until && ` · gültig bis ${formatDate(n.valid_until)}`}
              </div>
            </div>
            {canEdit && (
            <div className="button-row tight">
              <button
                type="button"
                className="small"
                aria-label="Hinweis ändern"
                onClick={() => setEditing({ id: n.id, text: n.text, valid_until: n.valid_until ?? "" })}
              >
                Ändern
              </button>
              <button
                type="button"
                className="small"
                disabled={action.busy}
                aria-label="Hinweis archivieren"
                onClick={() =>
                  window.confirm("Hinweis archivieren?") &&
                  action.run(() => api(`${base}/${n.id}/archive`, { method: "POST" }), "Hinweis archiviert.")
                }
              >
                Archivieren
              </button>
            </div>
            )}
          </div>
        ),
      )}
      {editing ? (
        <form
          className="note-form"
          onSubmit={(e) => {
            e.preventDefault();
            void save();
          }}
        >
          <label htmlFor="note-text">
            Wichtiger Hinweis <span className="field-hint">kurz und sachlich, keine Diagnosen oder Medikamente</span>
          </label>
          <textarea
            id="note-text"
            rows={2}
            maxLength={500}
            value={editing.text}
            onChange={(e) => setEditing({ ...editing, text: e.target.value })}
            required
          />
          <label htmlFor="note-until">Gültig bis (optional)</label>
          <input
            id="note-until"
            type="date"
            value={editing.valid_until}
            onChange={(e) => setEditing({ ...editing, valid_until: e.target.value })}
          />
          <div className="button-row">
            <button type="submit" className="small" disabled={action.busy}>
              Speichern
            </button>
            <button type="button" className="small" onClick={() => setEditing(null)}>
              Abbrechen
            </button>
          </div>
        </form>
      ) : (
        canEdit && (
        <button type="button" className="link" onClick={() => setEditing({ id: null, text: "", valid_until: "" })}>
          + Wichtigen Hinweis hinzufügen
        </button>
        )
      )}
      {action.feedback}
    </div>
  );
}
