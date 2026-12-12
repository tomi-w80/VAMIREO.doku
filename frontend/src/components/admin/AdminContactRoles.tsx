import { useCallback, useEffect, useState } from "react";
import { api, type ContactRoleItem } from "../../api";
import { Section, useSubmit } from "./common";

/** Kontaktrollen (z. B. Arzt/Ärztin, Gesetzliche Betreuung) – zentraler Katalog. */
export function AdminContactRoles() {
  const [items, setItems] = useState<ContactRoleItem[]>([]);
  const [name, setName] = useState("");
  const [editing, setEditing] = useState<{ id: string; name: string } | null>(null);
  const reload = useCallback(() => {
    api<ContactRoleItem[]>("/admin/contact-roles").then(setItems).catch(() => {});
  }, []);
  useEffect(reload, [reload]);
  const form = useSubmit(reload);

  return (
    <Section id="adm-croles" title="Kontaktrollen">
      <p className="muted">
        Rollen beschreiben, in welcher Funktion eine Kontaktperson mit Klienten verbunden ist.
        Eine Kontaktperson kann mehrere Rollen haben. Deaktivierte Rollen bleiben an bestehenden
        Zuordnungen erhalten, sind aber nicht mehr neu wählbar.
      </p>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Rolle</th>
              <th scope="col">Kontaktpersonen</th>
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
                        if (
                          await form.run(
                            () => api(`/admin/contact-roles/${r.id}`, { method: "PATCH", body: { name: editing.name } }),
                            "Rolle umbenannt.",
                          )
                        )
                          setEditing(null);
                      }}
                    >
                      <label htmlFor={`cr-${r.id}`} className="sr-only">
                        Neuer Name für {r.name}
                      </label>
                      <input
                        id={`cr-${r.id}`}
                        value={editing.name}
                        maxLength={100}
                        onChange={(e) => setEditing({ id: r.id, name: e.target.value })}
                        required
                      />
                      <button type="submit" className="small">
                        Speichern
                      </button>
                      <button type="button" className="small" onClick={() => setEditing(null)}>
                        Abbrechen
                      </button>
                    </form>
                  ) : (
                    r.name
                  )}
                </td>
                <td>{r.person_count}</td>
                <td>{r.is_active ? "aktiv" : <span className="badge">deaktiviert</span>}</td>
                <td className="actions">
                  {editing?.id !== r.id && (
                    <button type="button" className="small" onClick={() => setEditing({ id: r.id, name: r.name })}>
                      Umbenennen
                    </button>
                  )}
                  <button
                    type="button"
                    className="small"
                    disabled={form.busy}
                    onClick={() =>
                      form.run(
                        () =>
                          api(`/admin/contact-roles/${r.id}/${r.is_active ? "deactivate" : "activate"}`, {
                            method: "POST",
                          }),
                        `Rolle „${r.name}“ ${r.is_active ? "deaktiviert" : "aktiviert"}.`,
                      )
                    }
                  >
                    {r.is_active ? "Deaktivieren" : "Aktivieren"}
                  </button>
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
          if (await form.run(() => api("/admin/contact-roles", { method: "POST", body: { name } }), `Rolle „${name}“ angelegt.`))
            setName("");
        }}
      >
        <label htmlFor="cr-new">Neue Rolle</label>
        <input id="cr-new" value={name} maxLength={100} placeholder="z. B. Therapeut/in" onChange={(e) => setName(e.target.value)} required />
        <button type="submit" className="primary" disabled={form.busy}>
          Rolle anlegen
        </button>
      </form>
      {form.feedback}
    </Section>
  );
}
