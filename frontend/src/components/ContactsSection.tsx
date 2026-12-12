import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  api,
  formatDate,
  todayIso,
  type ClientContact,
  type ContactPersonBrief,
  type RoleRef,
} from "../api";
import { useSubmit } from "./admin/common";

const STATUS_TEXT = { active: "aktuell", future: "geplant", ended: "beendet" } as const;

function period(c: ClientContact): string {
  if (c.valid_until) return `${formatDate(c.valid_from)} – ${formatDate(c.valid_until)}`;
  return `seit ${formatDate(c.valid_from)}`;
}

/** Kontakte & Beteiligte der Klientenakte (n:m, mit Zeitraum). */
export function ContactsSection({ clientId, canEdit }: { clientId: string; canEdit: boolean }) {
  const [contacts, setContacts] = useState<ClientContact[] | null>(null);
  const [showEnded, setShowEnded] = useState(false);
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const [editForm, setEditForm] = useState({ valid_until: "", is_emergency: false, note: "" });
  const [notice, setNotice] = useState<string | null>(null);

  const reload = useCallback(() => {
    api<ClientContact[]>(`/clients/${encodeURIComponent(clientId)}/contacts${showEnded ? "?include_ended=true" : ""}`)
      .then(setContacts)
      .catch(() => setContacts([]));
  }, [clientId, showEnded]);
  useEffect(reload, [reload]);
  const action = useSubmit(reload);

  return (
    <div className="contacts">
      <div className="row-between">
        <h3>Kontakte &amp; Beteiligte</h3>
        {canEdit && !adding && (
          <button
            type="button"
            className="small"
            onClick={() => {
              setAdding(true);
              setNotice(null);
            }}
          >
            + Kontakt zuordnen
          </button>
        )}
      </div>
      {adding && (
        <AddContact
          clientId={clientId}
          onDone={(message) => {
            setAdding(false);
            setNotice(message ?? null);
            if (message) reload();
          }}
        />
      )}
      {notice && (
        <p className="success" role="status">
          {notice}
        </p>
      )}
      {contacts === null && <p role="status">Wird geladen …</p>}
      {contacts?.length === 0 && <p className="muted">Keine Kontakte zugeordnet.</p>}
      <ul className="contact-list">
        {contacts?.map((c) => (
          <li key={c.id} className={`contact contact--${c.status}`}>
            <div className="contact-head">
              <span className="contact-role">{c.role.name}</span>
              {c.is_emergency && <span className="status-badge status-badge--follow">Notfallkontakt</span>}
              {c.status !== "active" && <span className="badge">{STATUS_TEXT[c.status]}</span>}
            </div>
            <strong>{c.person.display_name}</strong>
            {c.person.kind === "person" && c.person.organization && <div className="muted">{c.person.organization}</div>}
            <div className="contact-ways">
              {c.person.phone && <a href={`tel:${c.person.phone.replace(/\s/g, "")}`}>Tel. {c.person.phone}</a>}
              {c.person.mobile && <a href={`tel:${c.person.mobile.replace(/\s/g, "")}`}>Mobil {c.person.mobile}</a>}
              {c.person.email && <a href={`mailto:${c.person.email}`}>{c.person.email}</a>}
            </div>
            {(c.person.street || c.person.city) && (
              <div className="muted">{[c.person.street, [c.person.postal_code, c.person.city].filter(Boolean).join(" ")].filter(Boolean).join(", ")}</div>
            )}
            {c.note && <div className="pre">{c.note}</div>}
            <div className="muted small-text">Zuordnung {period(c)}</div>

            {editing === c.id ? (
              <form
                className="contact-edit"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (
                    await action.run(
                      () =>
                        api(`/clients/${clientId}/contacts/${c.id}`, {
                          method: "PATCH",
                          body: {
                            valid_until: editForm.valid_until || null,
                            is_emergency: editForm.is_emergency,
                            note: editForm.note,
                          },
                        }),
                      "Zuordnung geändert.",
                    )
                  )
                    setEditing(null);
                }}
              >
                <label htmlFor={`ce-until-${c.id}`}>Ende der Zuordnung (optional)</label>
                <input
                  id={`ce-until-${c.id}`}
                  type="date"
                  min={c.valid_from}
                  value={editForm.valid_until}
                  onChange={(e) => setEditForm({ ...editForm, valid_until: e.target.value })}
                />
                <label className="checkbox">
                  <input
                    type="checkbox"
                    checked={editForm.is_emergency}
                    onChange={(e) => setEditForm({ ...editForm, is_emergency: e.target.checked })}
                  />
                  Notfallkontakt
                </label>
                <label htmlFor={`ce-note-${c.id}`}>Notiz</label>
                <input id={`ce-note-${c.id}`} maxLength={500} value={editForm.note} onChange={(e) => setEditForm({ ...editForm, note: e.target.value })} />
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
              <div className="button-row tight">
                <button
                  type="button"
                  className="small"
                  onClick={() => {
                    setEditing(c.id);
                    setEditForm({ valid_until: c.valid_until ?? "", is_emergency: c.is_emergency, note: c.note ?? "" });
                  }}
                >
                  Bearbeiten
                </button>
                {c.status !== "ended" && !c.valid_until && (
                  <button
                    type="button"
                    className="small"
                    disabled={action.busy}
                    onClick={() =>
                      window.confirm(`Zuordnung von ${c.person.display_name} zum heutigen Tag beenden?`) &&
                      action.run(
                        () => api(`/clients/${clientId}/contacts/${c.id}/end`, { method: "POST", body: {} }),
                        "Zuordnung beendet (bleibt in der Historie).",
                      )
                    }
                  >
                    Beenden
                  </button>
                )}
              </div>
              )
            )}
          </li>
        ))}
      </ul>
      <label className="checkbox">
        <input type="checkbox" checked={showEnded} onChange={(e) => setShowEnded(e.target.checked)} />
        Beendete Zuordnungen anzeigen
      </label>
      {action.feedback}
    </div>
  );
}

function AddContact({ clientId, onDone }: { clientId: string; onDone: (message?: string) => void }) {
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<ContactPersonBrief[]>([]);
  const [activeRoles, setActiveRoles] = useState<RoleRef[]>([]);
  const [person, setPerson] = useState<ContactPersonBrief | null>(null);
  const [form, setForm] = useState({ role_id: "", valid_from: todayIso(), valid_until: "", is_emergency: false, note: "" });
  const save = useSubmit();

  useEffect(() => {
    api<RoleRef[]>("/contact-roles").then(setActiveRoles).catch(() => {});
  }, []);
  useEffect(() => {
    const t = setTimeout(() => {
      api<ContactPersonBrief[]>(`/contact-persons?q=${encodeURIComponent(query.trim())}`).then(setHits).catch(() => {});
    }, 250);
    return () => clearTimeout(t);
  }, [query]);

  const choose = (p: ContactPersonBrief) => {
    setPerson(p);
    const usable = p.roles.filter((r) => activeRoles.some((a) => a.id === r.id));
    setForm((f) => ({ ...f, role_id: usable.length === 1 ? usable[0].id : "" }));
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!person) return;
    const ok = await save.run(
      () =>
        api(`/clients/${encodeURIComponent(clientId)}/contacts`, {
          method: "POST",
          body: {
            person_id: person.id,
            role_id: form.role_id,
            valid_from: form.valid_from,
            valid_until: form.valid_until || null,
            is_emergency: form.is_emergency,
            note: form.note || null,
          },
        }),
      "Kontakt zugeordnet.",
    );
    if (ok) onDone(`${person.display_name} wurde zugeordnet.`);
  };

  return (
    <div className="add-contact">
      {!person ? (
        <>
          <label htmlFor="ac-q">Kontaktperson suchen</label>
          <input id="ac-q" type="search" placeholder="Name, Organisation oder Ort" value={query} onChange={(e) => setQuery(e.target.value)} />
          <ul className="candidate-list short">
            {hits.map((p) => (
              <li key={p.id}>
                <button type="button" className="candidate" onClick={() => choose(p)}>
                  + {p.display_name}
                  <span className="muted"> · {p.roles.map((r) => r.name).join(", ")}{p.city ? ` · ${p.city}` : ""}</span>
                </button>
              </li>
            ))}
            {hits.length === 0 && <li className="muted">Keine Treffer.</li>}
          </ul>
          <p className="muted small-text">
            Neue Kontaktpersonen legen Sie unter VAMIREO.sys → Kontakte → Kontaktpersonen an.
          </p>
          <button type="button" className="small" onClick={() => onDone()}>
            Abbrechen
          </button>
        </>
      ) : (
        <form className="form-grid" onSubmit={submit}>
          <p>
            <strong>{person.display_name}</strong>{" "}
            <button type="button" className="link" onClick={() => setPerson(null)}>
              andere Person wählen
            </button>
          </p>
          <label htmlFor="ac-role">Rolle für diesen Klienten</label>
          <select id="ac-role" value={form.role_id} onChange={(e) => setForm({ ...form, role_id: e.target.value })} required>
            <option value="">– bitte wählen –</option>
            {person.roles
              .filter((r) => activeRoles.some((a) => a.id === r.id))
              .map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
          </select>
          <div className="field-row">
            <div>
              <label htmlFor="ac-from">Beginn</label>
              <input id="ac-from" type="date" value={form.valid_from} onChange={(e) => setForm({ ...form, valid_from: e.target.value })} required />
            </div>
            <div>
              <label htmlFor="ac-until">Ende (optional)</label>
              <input id="ac-until" type="date" min={form.valid_from} value={form.valid_until} onChange={(e) => setForm({ ...form, valid_until: e.target.value })} />
            </div>
          </div>
          <label className="checkbox">
            <input type="checkbox" checked={form.is_emergency} onChange={(e) => setForm({ ...form, is_emergency: e.target.checked })} />
            Notfallkontakt
          </label>
          <label htmlFor="ac-note">Notiz (optional, z. B. Aufgabenkreise)</label>
          <input id="ac-note" maxLength={500} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} />
          <div className="button-row">
            <button type="submit" className="primary" disabled={save.busy}>
              Zuordnen
            </button>
            <button type="button" className="small" onClick={() => onDone()}>
              Abbrechen
            </button>
          </div>
          {save.feedback}
        </form>
      )}
    </div>
  );
}
