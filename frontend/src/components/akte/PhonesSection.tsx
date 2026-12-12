import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, type CatalogItem, type ClientPhoneItem } from "../../api";
import { useSubmit } from "../admin/common";

type Form = { id: string | null; number: string; label: string; whatsapp_ok: boolean; note: string; purpose_ids: string[] };
const EMPTY: Form = { id: null, number: "", label: "", whatsapp_ok: false, note: "", purpose_ids: [] };

/**
 * Telefonnummern des Klienten mit Zwecken (Kontakt, Notfallinfo, Terminmitteilung …).
 * Die Zwecke bestimmen, für welche Mitteilungen eine Nummer verwendet wird (ADR 0006).
 */
export function PhonesSection({
  clientId,
  canEdit,
  onMessage,
}: {
  clientId: string;
  canEdit: boolean;
  /** Vorhanden, wenn der Benutzer Mitteilungen senden darf. */
  onMessage?: () => void;
}) {
  const base = `/clients/${encodeURIComponent(clientId)}/phones`;
  const [phones, setPhones] = useState<ClientPhoneItem[] | null>(null);
  const [purposes, setPurposes] = useState<CatalogItem[]>([]);
  const [form, setForm] = useState<Form | null>(null);

  const reload = useCallback(() => {
    api<ClientPhoneItem[]>(base)
      .then(setPhones)
      .catch(() => setPhones([]));
  }, [base]);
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
    const body = {
      number: form.number,
      label: form.label || null,
      whatsapp_ok: form.whatsapp_ok,
      note: form.note || null,
      purpose_ids: form.purpose_ids,
    };
    const ok = await action.run(
      () => (form.id ? api(`${base}/${form.id}`, { method: "PUT", body }) : api(base, { method: "POST", body })),
      "Telefonnummer gespeichert.",
    );
    if (ok) setForm(null);
  };

  const togglePurpose = (id: string) =>
    form &&
    setForm({
      ...form,
      purpose_ids: form.purpose_ids.includes(id) ? form.purpose_ids.filter((x) => x !== id) : [...form.purpose_ids, id],
    });

  return (
    <div className="contacts">
      <div className="row-between">
        <h3>Telefonnummern</h3>
        <div className="button-row tight">
          {onMessage && (
            <button type="button" className="small" onClick={onMessage}>
              Mitteilung senden
            </button>
          )}
          {canEdit && !form && (
            <button type="button" className="small" onClick={() => setForm(EMPTY)}>
              + Telefonnummer
            </button>
          )}
        </div>
      </div>
      {phones === null && <p role="status">Wird geladen …</p>}
      {phones?.length === 0 && !form && <p className="muted">Keine Telefonnummern hinterlegt.</p>}
      {phones && phones.length > 0 && (
        <ul className="plain phone-list">
          {phones.map((p) => (
            <li key={p.id}>
              <div>
                <a href={`tel:${p.number}`} className="phone-number">
                  {p.number}
                </a>
                {p.label && <span className="muted"> · {p.label}</span>}
                {p.whatsapp_ok && <span className="badge badge--wa">WhatsApp</span>}
                <div className="mc-tags">
                  {p.purposes.map((x) => (
                    <span key={x.id} className="mc-dep mc-dep--4">
                      {x.name}
                    </span>
                  ))}
                  {p.purposes.length === 0 && <span className="muted small-text">kein Zweck – wird für Mitteilungen nicht verwendet</span>}
                </div>
                {p.note && <div className="muted small-text">{p.note}</div>}
              </div>
              {canEdit && (
                <div className="button-row tight">
                  <button
                    type="button"
                    className="small"
                    aria-label={`Telefonnummer ${p.number} ändern`}
                    onClick={() =>
                      setForm({ id: p.id, number: p.number, label: p.label ?? "", whatsapp_ok: p.whatsapp_ok, note: p.note ?? "", purpose_ids: p.purposes.map((x) => x.id) })
                    }
                  >
                    Ändern
                  </button>
                  <button
                    type="button"
                    className="small"
                    disabled={action.busy}
                    aria-label={`Telefonnummer ${p.number} archivieren`}
                    onClick={() =>
                      window.confirm(`Telefonnummer ${p.number} archivieren? Sie wird dann nicht mehr verwendet.`) &&
                      action.run(() => api(`${base}/${p.id}/archive`, { method: "POST" }), "Telefonnummer archiviert.")
                    }
                  >
                    Archivieren
                  </button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      {form && (
        <form className="add-contact form-grid" onSubmit={submit}>
          <div className="field-row">
            <div>
              <label htmlFor="ph-number">
                Rufnummer <span className="field-hint">mit Vorwahl, z. B. 0170 1234567</span>
              </label>
              <input id="ph-number" type="tel" maxLength={40} value={form.number} onChange={(e) => setForm({ ...form, number: e.target.value })} required />
            </div>
            <div>
              <label htmlFor="ph-label">Bezeichnung (optional)</label>
              <input id="ph-label" maxLength={100} value={form.label} placeholder="z. B. Handy" onChange={(e) => setForm({ ...form, label: e.target.value })} />
            </div>
          </div>
          <fieldset>
            <legend>
              Zwecke <span className="field-hint">wofür die Nummer verwendet werden darf</span>
            </legend>
            {purposes.map((p) => (
              <label key={p.id} className="checkbox">
                <input type="checkbox" checked={form.purpose_ids.includes(p.id)} onChange={() => togglePurpose(p.id)} />
                {p.name}
              </label>
            ))}
            {purposes.length === 0 && <p className="muted">Es sind noch keine Rufnummernzwecke angelegt.</p>}
          </fieldset>
          <label className="checkbox">
            <input type="checkbox" checked={form.whatsapp_ok} onChange={(e) => setForm({ ...form, whatsapp_ok: e.target.checked })} />
            Darf unter dieser Nummer per WhatsApp informiert werden
          </label>
          <label htmlFor="ph-note">Notiz (optional)</label>
          <input id="ph-note" maxLength={300} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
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
    </div>
  );
}
