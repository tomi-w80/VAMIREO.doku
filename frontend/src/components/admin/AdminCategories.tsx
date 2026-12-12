import { useCallback, useEffect, useState } from "react";
import { api, type Category } from "../../api";
import { Section, useSubmit } from "./common";

/** Dokumentationskategorien (DOK-009) – nur Organisationsadministration. */
export function AdminCategories() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [name, setName] = useState("");
  const reload = useCallback(() => {
    api<Category[]>("/admin/doc-categories").then(setCategories).catch(() => {});
  }, []);
  useEffect(reload, [reload]);
  const form = useSubmit(reload);

  return (
    <Section id="adm-cat" title="Dokumentationskategorien">
      <p className="muted">
        Kategorien ordnen Dokumentationen fachlich (z. B. Verlaufsbericht, Gespräch). Deaktivierte
        Kategorien bleiben in bestehenden Dokumentationen erhalten, sind aber nicht mehr wählbar.
      </p>
      <ul className="plain">
        {categories.map((c) => (
          <li key={c.id} className="row-between">
            <span>
              {c.name} {!c.is_active && <span className="badge">deaktiviert</span>}
            </span>
            <button
              type="button"
              className="small"
              disabled={form.busy}
              onClick={() =>
                form.run(
                  () =>
                    api(`/admin/doc-categories/${c.id}/${c.is_active ? "deactivate" : "activate"}`, {
                      method: "POST",
                    }),
                  `Kategorie „${c.name}“ ${c.is_active ? "deaktiviert" : "aktiviert"}.`,
                )
              }
            >
              {c.is_active ? "Deaktivieren" : "Aktivieren"}
            </button>
          </li>
        ))}
        {categories.length === 0 && <li className="muted">Noch keine Kategorien angelegt.</li>}
      </ul>
      <form
        className="form-grid"
        onSubmit={async (e) => {
          e.preventDefault();
          if (
            await form.run(
              () => api("/admin/doc-categories", { method: "POST", body: { name } }),
              `Kategorie „${name}“ angelegt.`,
            )
          )
            setName("");
        }}
      >
        <label htmlFor="cat-name">Neue Kategorie</label>
        <input id="cat-name" value={name} maxLength={100} onChange={(e) => setName(e.target.value)} required />
        <button type="submit" className="primary" disabled={form.busy}>
          Kategorie anlegen
        </button>
      </form>
      {form.feedback}
    </Section>
  );
}
