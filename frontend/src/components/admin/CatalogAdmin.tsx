import { useCallback, useEffect, useState } from "react";
import { api, type CatalogItem } from "../../api";
import { Section, useSubmit } from "./common";

type Props = { path: string; title: string; intro: string; newLabel: string; usageLabel: string; placeholder?: string };

/** Einfacher Katalog (anlegen, umbenennen, aktivieren/deaktivieren) – z. B. Dokumentarten. */
export function CatalogAdmin({ path, title, intro, newLabel, usageLabel, placeholder }: Props) {
  const [items, setItems] = useState<CatalogItem[]>([]);
  const [name, setName] = useState("");
  const [editing, setEditing] = useState<{ id: string; name: string } | null>(null);
  const reload = useCallback(() => {
    api<CatalogItem[]>(`/admin/${path}`).then(setItems).catch(() => {});
  }, [path]);
  useEffect(reload, [reload]);
  const form = useSubmit(reload);

  return (
    <Section id={`cat-${path}`} title={title}>
      <p className="muted">{intro}</p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Bezeichnung</th>
              <th scope="col">{usageLabel}</th>
              <th scope="col">Status</th>
              <th scope="col">
                <span className="sr-only">Aktionen</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {items.map((r) => (
              <tr key={r.id}>
                <td>
                  {editing?.id === r.id ? (
                    <form
                      className="inline-form"
                      onSubmit={async (e) => {
                        e.preventDefault();
                        if (await form.run(() => api(`/admin/${path}/${r.id}`, { method: "PATCH", body: { name: editing.name } }), "Umbenannt."))
                          setEditing(null);
                      }}
                    >
                      <label htmlFor={`c-${r.id}`} className="sr-only">
                        Neuer Name für {r.name}
                      </label>
                      <input id={`c-${r.id}`} value={editing.name} maxLength={150} onChange={(e) => setEditing({ id: r.id, name: e.target.value })} required />
                      <button type="submit" className="small">
                        Speichern
                      </button>
                      <button type="button" className="small" onClick={() => setEditing(null)}>
                        Abbrechen
                      </button>
                    </form>
                  ) : (
                    <>
                      {r.name}
                      {r.key && <span className="badge" title="Wird von der Software geprüft">System</span>}
                    </>
                  )}
                </td>
                <td>{r.usage}</td>
                <td>{r.is_active ? "aktiv" : <span className="badge">deaktiviert</span>}</td>
                <td className="actions">
                  {editing?.id !== r.id && (
                    <button type="button" className="small" onClick={() => setEditing({ id: r.id, name: r.name })}>
                      Umbenennen
                    </button>
                  )}
                  {!(r.key && r.is_active) && (
                    <button
                      type="button"
                      className="small"
                      disabled={form.busy}
                      onClick={() =>
                        form.run(
                          () => api(`/admin/${path}/${r.id}/${r.is_active ? "deactivate" : "activate"}`, { method: "POST" }),
                          `„${r.name}“ ${r.is_active ? "deaktiviert" : "aktiviert"}.`,
                        )
                      }
                    >
                      {r.is_active ? "Deaktivieren" : "Aktivieren"}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <form
        className="form-grid"
        onSubmit={async (e) => {
          e.preventDefault();
          if (await form.run(() => api(`/admin/${path}`, { method: "POST", body: { name } }), `„${name}“ angelegt.`)) setName("");
        }}
      >
        <label htmlFor={`c-new-${path}`}>{newLabel}</label>
        <input id={`c-new-${path}`} value={name} maxLength={150} placeholder={placeholder} onChange={(e) => setName(e.target.value)} required />
        <button type="submit" className="primary" disabled={form.busy}>
          Anlegen
        </button>
      </form>
      {form.feedback}
    </Section>
  );
}
