import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, ApiError, type ContactPerson, type ContactRoleItem } from "../../api";

type Duplicate = {
  id: string;
  display_name: string;
  organization: string | null;
  city: string | null;
  is_active: boolean;
  roles: string[];
};
import { Section, useSubmit } from "./common";

type Form = {
  kind: "person" | "organization";
  title: string;
  first_name: string;
  last_name: string;
  organization: string;
  street: string;
  postal_code: string;
  city: string;
  phone: string;
  mobile: string;
  email: string;
  notes: string;
  whatsapp_ok: boolean;
  role_ids: string[];
};

const EMPTY: Form = {
  kind: "person",
  title: "",
  first_name: "",
  last_name: "",
  organization: "",
  street: "",
  postal_code: "",
  city: "",
  phone: "",
  mobile: "",
  email: "",
  notes: "",
  whatsapp_ok: false,
  role_ids: [],
};

function toForm(p: ContactPerson): Form {
  return {
    kind: p.kind,
    title: p.title ?? "",
    first_name: p.first_name ?? "",
    last_name: p.last_name ?? "",
    organization: p.organization ?? "",
    street: p.street ?? "",
    postal_code: p.postal_code ?? "",
    city: p.city ?? "",
    phone: p.phone ?? "",
    mobile: p.mobile ?? "",
    email: p.email ?? "",
    notes: p.notes ?? "",
    whatsapp_ok: p.whatsapp_ok,
    role_ids: p.roles.map((r) => r.id),
  };
}

const orNull = (v: string) => (v.trim() ? v.trim() : null);

/** Kontaktpersonen – Rechte aus „Rollen & Rechte“ (contacts.read/edit/archive, Nr. 26). */
export function AdminContactPersons({ canEdit, canArchive }: { canEdit: boolean; canArchive: boolean }) {
  const [persons, setPersons] = useState<ContactPerson[] | null>(null);
  const [roles, setRoles] = useState<ContactRoleItem[]>([]);
  const [query, setQuery] = useState("");
  const [archived, setArchived] = useState(false);
  const [editing, setEditing] = useState<ContactPerson | "new" | null>(null);
  const [form, setForm] = useState<Form>(EMPTY);
  const [reloadKey, setReloadKey] = useState(0);
  const [duplicates, setDuplicates] = useState<Duplicate[] | null>(null);
  const save = useSubmit(() => setReloadKey((k) => k + 1));
  const listAction = useSubmit(() => setReloadKey((k) => k + 1));

  useEffect(() => {
    api<ContactRoleItem[]>("/admin/contact-roles").then(setRoles).catch(() => {});
  }, []);

  const load = useCallback(() => {
    const params = new URLSearchParams();
    if (query.trim()) params.set("q", query.trim());
    if (archived) params.set("include_archived", "true");
    api<ContactPerson[]>(`/admin/contact-persons?${params}`).then(setPersons).catch(() => setPersons([]));
  }, [query, archived]);
  useEffect(() => {
    const t = setTimeout(load, 250);
    return () => clearTimeout(t);
  }, [load, reloadKey]);

  const open = (p: ContactPerson | "new") => {
    setEditing(p);
    setForm(p === "new" ? EMPTY : toForm(p));
    setDuplicates(null);
    save.clear();
  };

  const openDuplicate = async (dup: Duplicate) => {
    const params = new URLSearchParams({ q: dup.display_name.split(" ").pop() ?? "", include_archived: "true" });
    const found = await api<ContactPerson[]>(`/admin/contact-persons?${params}`);
    const person = found.find((p) => p.id === dup.id);
    if (person) open(person);
  };

  const submit = async (e: FormEvent, confirmDuplicate = false) => {
    e.preventDefault();
    const body = {
      kind: form.kind,
      title: orNull(form.title),
      first_name: orNull(form.first_name),
      last_name: form.kind === "person" ? orNull(form.last_name) : null,
      organization: orNull(form.organization),
      street: orNull(form.street),
      postal_code: orNull(form.postal_code),
      city: orNull(form.city),
      phone: orNull(form.phone),
      mobile: orNull(form.mobile),
      email: orNull(form.email),
      notes: orNull(form.notes),
      whatsapp_ok: form.whatsapp_ok,
      role_ids: form.role_ids,
      confirm_duplicate: confirmDuplicate,
    };
    setDuplicates(null);
    try {
      if (editing === "new") await api("/admin/contact-persons", { method: "POST", body });
      else if (editing) await api(`/admin/contact-persons/${editing.id}`, { method: "PUT", body });
    } catch (err) {
      const dups = err instanceof ApiError ? (err.detail as { duplicates?: Duplicate[] })?.duplicates : undefined;
      if (err instanceof ApiError && err.status === 409 && dups) {
        setDuplicates(dups);
        return;
      }
      await save.run(() => Promise.reject(err), "");
      return;
    }
    setEditing(null);
    setReloadKey((k) => k + 1);
  };

  const field = (key: keyof Form, label: string, props: Record<string, unknown> = {}) => (
    <div>
      <label htmlFor={`cp-${key}`}>{label}</label>
      <input
        id={`cp-${key}`}
        value={form[key] as string}
        onChange={(e) => setForm({ ...form, [key]: e.target.value })}
        {...props}
      />
    </div>
  );

  if (editing) {
    const selectableRoles = roles.filter((r) => r.is_active || form.role_ids.includes(r.id));
    return (
      <Section
        id="adm-cp-edit"
        title={editing === "new" ? "Neue Kontaktperson" : `Bearbeiten: ${editing.display_name}`}
        actions={
          <button type="button" className="link" onClick={() => setEditing(null)}>
            ← Zurück zur Liste
          </button>
        }
      >
        <form className="form-grid" onSubmit={submit}>
          <fieldset>
            <legend>Art</legend>
            <label className="checkbox">
              <input type="radio" name="kind" checked={form.kind === "person"} onChange={() => setForm({ ...form, kind: "person" })} />
              Person (z. B. Ärztin, gesetzlicher Betreuer)
            </label>
            <label className="checkbox">
              <input type="radio" name="kind" checked={form.kind === "organization"} onChange={() => setForm({ ...form, kind: "organization" })} />
              Organisation / Stelle (z. B. Kostenträger, Behörde)
            </label>
          </fieldset>
          {form.kind === "person" ? (
            <div className="field-row">
              {field("title", "Titel (optional)", { placeholder: "z. B. Dr. med." })}
              {field("first_name", "Vorname")}
              {field("last_name", "Nachname", { required: true })}
            </div>
          ) : null}
          {field("organization", form.kind === "person" ? "Praxis / Organisation (optional)" : "Name der Organisation", {
            required: form.kind === "organization",
          })}
          <div className="field-row">
            {field("street", "Straße, Hausnummer")}
            {field("postal_code", "PLZ", { inputMode: "numeric", maxLength: 10 })}
            {field("city", "Ort")}
          </div>
          <div className="field-row">
            {field("phone", "Telefon", { type: "tel" })}
            {field("mobile", "Mobil", { type: "tel" })}
            {field("email", "E-Mail", { type: "email" })}
          </div>
          <label className="checkbox">
            <input
              type="checkbox"
              checked={form.whatsapp_ok}
              onChange={(e) => setForm({ ...form, whatsapp_ok: e.target.checked })}
            />
            Darf unter der Mobilnummer per WhatsApp informiert werden (z. B. als Notfallkontakt)
          </label>
          <fieldset>
            <legend>Rollen (mindestens eine)</legend>
            {selectableRoles.map((r) => (
              <label key={r.id} className="checkbox">
                <input
                  type="checkbox"
                  checked={form.role_ids.includes(r.id)}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      role_ids: e.target.checked ? [...form.role_ids, r.id] : form.role_ids.filter((x) => x !== r.id),
                    })
                  }
                />
                {r.name}
                {!r.is_active && " (deaktiviert)"}
              </label>
            ))}
          </fieldset>
          <label htmlFor="cp-notes">Notizen (optional)</label>
          <textarea id="cp-notes" rows={3} maxLength={5000} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          {duplicates && (
            <div className="warning dup-box" role="alert">
              <strong>Möglicherweise gibt es diese Kontaktperson bereits:</strong>
              <ul>
                {duplicates.map((d) => (
                  <li key={d.id}>
                    {d.display_name}
                    {d.organization && d.organization !== d.display_name ? `, ${d.organization}` : ""}
                    {d.city ? ` (${d.city})` : ""} – {d.roles.join(", ")}
                    {!d.is_active && " – archiviert"}{" "}
                    <button type="button" className="link" onClick={() => openDuplicate(d)}>
                      öffnen
                    </button>
                  </li>
                ))}
              </ul>
              <button type="button" className="small" onClick={(e) => submit(e as unknown as FormEvent, true)}>
                Trotzdem speichern
              </button>
            </div>
          )}
          <button type="submit" className="primary" disabled={save.busy || form.role_ids.length === 0}>
            Speichern
          </button>
        </form>
        {save.feedback}
      </Section>
    );
  }

  return (
    <Section
      id="adm-cp"
      title="Kontaktpersonen"
      actions={
        canEdit && (
          <button type="button" className="primary secondary" onClick={() => open("new")}>
            + Neue Kontaktperson
          </button>
        )
      }
    >
      <p className="muted">
        Externe Personen und Stellen mit Bezug zu Klienten (Ärzte, gesetzliche Betreuung,
        Kostenträger …). Die Zuordnung zu Klienten erfolgt in der jeweiligen Klientenakte.
      </p>
      <label htmlFor="cp-search">Suche nach Name, Organisation oder Ort</label>
      <input id="cp-search" type="search" value={query} onChange={(e) => setQuery(e.target.value)} />
      <label className="checkbox">
        <input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} />
        Archivierte anzeigen
      </label>
      {persons === null && <p role="status">Wird geladen …</p>}
      {persons?.length === 0 && <p className="muted">Keine Kontaktpersonen gefunden.</p>}
      {persons && persons.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Rollen</th>
                <th scope="col">Erreichbarkeit</th>
                <th scope="col">Klienten</th>
                <th scope="col">
                  <span className="sr-only">Aktionen</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {persons.map((p) => (
                <tr key={p.id}>
                  <td>
                    <strong>{p.display_name}</strong>
                    {p.kind === "person" && p.organization && <div className="muted">{p.organization}</div>}
                    {!p.is_active && <span className="badge">archiviert</span>}
                  </td>
                  <td>{p.roles.map((r) => r.name).join(", ")}</td>
                  <td>
                    {[p.phone, p.mobile, p.email].filter(Boolean).join(" · ") || "–"}
                    {p.city && <div className="muted">{p.city}</div>}
                  </td>
                  <td>{p.client_count}</td>
                  <td className="actions">
                    {canEdit && (
                      <button type="button" className="small" onClick={() => open(p)} aria-label={`${p.display_name} bearbeiten`}>
                        Bearbeiten
                      </button>
                    )}
                    {canArchive && (
                      <button
                        type="button"
                        className="small"
                        disabled={listAction.busy}
                        onClick={() =>
                          listAction.run(
                            () => api(`/admin/contact-persons/${p.id}/${p.is_active ? "archive" : "restore"}`, { method: "POST" }),
                            `„${p.display_name}“ ${p.is_active ? "archiviert" : "reaktiviert"}.`,
                          )
                        }
                      >
                        {p.is_active ? "Archivieren" : "Reaktivieren"}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {listAction.feedback}
      {save.feedback}
    </Section>
  );
}
