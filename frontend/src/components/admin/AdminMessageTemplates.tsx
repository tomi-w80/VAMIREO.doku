import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, type CatalogItem, type MessageTemplateItem } from "../../api";
import { renderTemplate } from "../Messages";
import { Section, useSubmit } from "./common";

type Form = { id: string | null; name: string; purpose_id: string; whatsapp_name: string; language: string; body: string };
const EMPTY: Form = { id: null, name: "", purpose_id: "", whatsapp_name: "", language: "de", body: "" };

/** Nachrichtenvorlagen: Texte, die bei Meta als WhatsApp-Vorlage freigegeben sind (ADR 0006). */
export function AdminMessageTemplates() {
  const [items, setItems] = useState<MessageTemplateItem[] | null>(null);
  const [purposes, setPurposes] = useState<CatalogItem[]>([]);
  const [form, setForm] = useState<Form | null>(null);
  const reload = useCallback(() => {
    api<MessageTemplateItem[]>("/admin/message-templates")
      .then(setItems)
      .catch(() => setItems([]));
  }, []);
  useEffect(reload, [reload]);
  useEffect(() => {
    api<CatalogItem[]>("/phone-purposes")
      .then(setPurposes)
      .catch(() => {});
  }, []);
  const action = useSubmit(reload);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!form) return;
    const body = { name: form.name, purpose_id: form.purpose_id, whatsapp_name: form.whatsapp_name, language: form.language, body: form.body };
    const ok = await action.run(
      () =>
        form.id
          ? api(`/admin/message-templates/${form.id}`, { method: "PUT", body })
          : api("/admin/message-templates", { method: "POST", body }),
      `Vorlage „${form.name}“ gespeichert.`,
    );
    if (ok) setForm(null);
  };

  return (
    <Section
      id="adm-msg-tpl"
      title="Nachrichtenvorlagen"
      actions={
        !form && (
          <button type="button" className="primary secondary" onClick={() => setForm(EMPTY)}>
            + Neue Vorlage
          </button>
        )
      }
    >
      <p className="muted">
        WhatsApp erlaubt für Mitteilungen der Einrichtung nur Texte, die vorher bei Meta als Vorlage
        eingereicht und freigegeben wurden. Hier wird jede freigegebene Vorlage mit ihrem Namen bei
        Meta und demselben Text hinterlegt. Platzhalter wie {"{{1}}"} füllt der Absender beim Senden.
      </p>

      {form && (
        <form className="add-contact form-grid" onSubmit={submit}>
          <label htmlFor="mt-name">Bezeichnung in VAMIREO</label>
          <input id="mt-name" maxLength={100} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="z. B. Fahrdienst fällt aus" required />
          <label htmlFor="mt-purpose">
            Zweck <span className="field-hint">bestimmt, an welche Rufnummern die Mitteilung geht</span>
          </label>
          <select id="mt-purpose" value={form.purpose_id} onChange={(e) => setForm({ ...form, purpose_id: e.target.value })} required>
            <option value="">– bitte wählen –</option>
            {purposes.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
          <div className="field-row">
            <div>
              <label htmlFor="mt-wa">
                Name der Vorlage bei Meta <span className="field-hint">Kleinbuchstaben, Ziffern, Unterstrich</span>
              </label>
              <input id="mt-wa" maxLength={100} pattern="[a-z0-9_]+" value={form.whatsapp_name} onChange={(e) => setForm({ ...form, whatsapp_name: e.target.value })} placeholder="fahrdienst_ausfall" required />
            </div>
            <div>
              <label htmlFor="mt-lang">Sprache</label>
              <input id="mt-lang" maxLength={5} pattern="[a-z]{2}(_[A-Z]{2})?" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })} required />
            </div>
          </div>
          <label htmlFor="mt-body">
            Text <span className="field-hint">genau wie bei Meta freigegeben; Platzhalter {"{{1}}"}, {"{{2}}"} …</span>
          </label>
          <textarea id="mt-body" rows={4} maxLength={1024} value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} required />
          {form.body && <div className="msg-bubble">{renderTemplate(form.body, [])}</div>}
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

      {items === null && <p role="status">Wird geladen …</p>}
      {items?.length === 0 && !form && <p className="muted">Noch keine Vorlagen angelegt.</p>}
      {items && items.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Vorlage</th>
                <th scope="col">Zweck</th>
                <th scope="col">Name bei Meta</th>
                <th scope="col">
                  <span className="sr-only">Aktionen</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((t) => (
                <tr key={t.id} className={t.is_active ? undefined : "row-archived"}>
                  <td>
                    <strong>{t.name}</strong>
                    {!t.is_active && <span className="badge">inaktiv</span>}
                    <div className="small-text">{t.body}</div>
                  </td>
                  <td>{t.purpose.name}</td>
                  <td>
                    <code>{t.whatsapp_name}</code> ({t.language})
                  </td>
                  <td className="actions">
                    <button
                      type="button"
                      className="small"
                      aria-label={`Vorlage ${t.name} ändern`}
                      onClick={() => setForm({ id: t.id, name: t.name, purpose_id: t.purpose.id, whatsapp_name: t.whatsapp_name, language: t.language, body: t.body })}
                    >
                      Ändern
                    </button>
                    <button
                      type="button"
                      className="small"
                      disabled={action.busy}
                      aria-label={`Vorlage ${t.name} ${t.is_active ? "deaktivieren" : "aktivieren"}`}
                      onClick={() =>
                        action.run(
                          () => api(`/admin/message-templates/${t.id}/${t.is_active ? "deactivate" : "activate"}`, { method: "POST" }),
                          `Vorlage „${t.name}“ ${t.is_active ? "deaktiviert" : "aktiviert"}.`,
                        )
                      }
                    >
                      {t.is_active ? "Deaktivieren" : "Aktivieren"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Section>
  );
}
