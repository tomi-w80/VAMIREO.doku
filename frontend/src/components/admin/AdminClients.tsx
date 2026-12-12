import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import {
  api,
  ApiError,
  FIELD_LABELS,
  formatDate,
  formatDateTime,
  formatValue,
  type AdminClient,
  type AdminClientDetail,
  type HistoryEntry,
} from "../../api";
import { Section, useSubmit } from "./common";

const SOURCE_LABELS: Record<string, string> = {
  manual: "Manuell",
  import: "CSV-Import",
  correction: "Korrektur Kundennummer",
  archive: "Archiviert",
  restore: "Reaktiviert",
  photo: "Profilfoto",
};

type EditForm = {
  first_name: string;
  last_name: string;
  birth_date: string;
  birth_place: string;
  entry_date: string;
  department: string;
  salutation: string;
  street: string;
  house_number: string;
  postal_code: string;
  city: string;
  district: string;
  contract_start: string;
  personnel_number: string;
};

/** Freiwillige Felder: leer bedeutet „kein Wert“. */
const OPTIONAL_FIELDS = [
  "birth_date",
  "birth_place",
  "entry_date",
  "department",
  "salutation",
  "street",
  "house_number",
  "postal_code",
  "city",
  "district",
  "contract_start",
  "personnel_number",
] as const;

function toBody(form: EditForm) {
  const optional = Object.fromEntries(OPTIONAL_FIELDS.map((f) => [f, nullable(form[f])]));
  return { first_name: form.first_name, last_name: form.last_name, ...optional };
}

const emptyNew = { customer_number: "", ...emptyEdit() };
function emptyEdit(): EditForm {
  return {
    first_name: "",
    last_name: "",
    birth_date: "",
    birth_place: "",
    entry_date: "",
    department: "",
    salutation: "",
    street: "",
    house_number: "",
    postal_code: "",
    city: "",
    district: "",
    contract_start: "",
    personnel_number: "",
  };
}
const nullable = (v: string) => (v.trim() === "" ? null : v.trim());

// ------------------------------------------------------------------ Liste

export function AdminClients() {
  const [selected, setSelected] = useState<string | null>(null);
  if (selected) return <ClientEditor id={selected} onBack={() => setSelected(null)} />;
  return <ClientList onOpen={setSelected} />;
}

function ClientList({ onOpen }: { onOpen: (id: string) => void }) {
  const [query, setQuery] = useState("");
  const [archived, setArchived] = useState(false);
  const [clients, setClients] = useState<AdminClient[] | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(() => {
      const params = new URLSearchParams({ limit: "500" });
      if (query.trim()) params.set("q", query.trim());
      if (archived) params.set("include_archived", "true");
      api<AdminClient[]>(`/admin/clients?${params}`)
        .then((data) => !cancelled && setClients(data))
        .catch(() => !cancelled && setClients([]));
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [query, archived, reloadKey]);

  const create = useSubmit(() => setReloadKey((k) => k + 1));
  const [form, setForm] = useState(emptyNew);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const body = {
      customer_number: form.customer_number.trim(),
      ...toBody(form),
    };
    if (
      await create.run(
        () => api("/admin/clients", { method: "POST", body }),
        `Klient „${form.first_name} ${form.last_name}“ angelegt.`,
      )
    )
      setForm(emptyNew);
  };

  return (
    <>
      <Section
        id="adm-clients"
        title="Klienten"
        actions={
          <a
            className="button-link"
            href={`/api/admin/clients/export${archived ? "?include_archived=true" : ""}`}
            download
          >
            CSV exportieren
          </a>
        }
      >
        <label htmlFor="ac-search">Suche nach Name oder Kundennummer</label>
        <input
          id="ac-search"
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <label className="checkbox">
          <input type="checkbox" checked={archived} onChange={(e) => setArchived(e.target.checked)} />
          Archivierte Klienten anzeigen
        </label>
        {clients === null && <p role="status">Wird geladen …</p>}
        {clients?.length === 0 && <p className="muted">Keine Klienten gefunden.</p>}
        {clients && clients.length > 0 && (
          <ul className="client-list">
            {clients.map((c) => (
              <li key={c.id}>
                <button type="button" className="client-row" onClick={() => onOpen(c.id)}>
                  <span className="client-name">
                    {c.last_name}, {c.first_name}
                    {!c.is_active && <span className="badge">archiviert</span>}
                  </span>
                  <span className="client-meta">
                    Nr. {c.customer_number} · geb. {formatDate(c.birth_date)}
                    {c.department ? ` · ${c.department}` : ""}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section id="adm-client-new" title="Klient manuell anlegen">
        <p className="muted">
          Im Regelbetrieb kommen Klienten über den CSV-Import aus dem führenden System. Bitte nur
          erfundene Testdaten verwenden.
        </p>
        <form className="form-grid" onSubmit={submit}>
          <label htmlFor="n-nr">Kundennummer</label>
          <input
            id="n-nr"
            value={form.customer_number}
            onChange={(e) => setForm({ ...form, customer_number: e.target.value })}
            required
          />
          <ClientFields prefix="n" form={form} onChange={(v) => setForm({ ...form, ...v })} />
          <button type="submit" className="primary" disabled={create.busy}>
            Klient anlegen
          </button>
        </form>
        {create.feedback}
      </Section>
    </>
  );
}

function ClientFields({
  prefix,
  form,
  onChange,
}: {
  prefix: string;
  form: EditForm;
  onChange: (v: Partial<EditForm>) => void;
}) {
  const field = (name: keyof EditForm, type = "text", required = false, maxLength = 100) => (
    <>
      <label htmlFor={`${prefix}-${name}`}>
        {FIELD_LABELS[name]}
        {required ? "" : " (optional)"}
      </label>
      <input
        id={`${prefix}-${name}`}
        type={type}
        value={form[name]}
        maxLength={type === "text" ? maxLength : undefined}
        onChange={(e) => onChange({ [name]: e.target.value })}
        required={required}
      />
    </>
  );
  return (
    <>
      {field("salutation", "text", false, 30)}
      {field("first_name", "text", true)}
      {field("last_name", "text", true)}
      {field("birth_date", "date")}
      {field("birth_place")}
      {field("entry_date", "date")}
      {field("contract_start", "date")}
      {field("personnel_number", "text", false, 50)}
      {field("department")}
      {field("street")}
      {field("house_number", "text", false, 20)}
      {field("postal_code", "text", false, 10)}
      {field("city")}
      {field("district")}
    </>
  );
}

// ------------------------------------------------------------------ Bearbeiten

function toForm(c: AdminClientDetail): EditForm {
  return {
    first_name: c.first_name,
    last_name: c.last_name,
    birth_date: c.birth_date ?? "",
    birth_place: c.birth_place ?? "",
    entry_date: c.entry_date ?? "",
    department: c.department ?? "",
    salutation: c.salutation ?? "",
    street: c.street ?? "",
    house_number: c.house_number ?? "",
    postal_code: c.postal_code ?? "",
    city: c.city ?? "",
    district: c.district ?? "",
    contract_start: c.contract_start ?? "",
    personnel_number: c.personnel_number ?? "",
  };
}

function ClientEditor({ id, onBack }: { id: string; onBack: () => void }) {
  const [client, setClient] = useState<AdminClientDetail | null>(null);
  const [form, setForm] = useState<EditForm>(emptyEdit());
  const [history, setHistory] = useState<HistoryEntry[]>([]);
  const [photoKey, setPhotoKey] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [dirty, setDirty] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);

  const apply = useCallback((c: AdminClientDetail) => {
    setClient(c);
    setForm(toForm(c));
    setDirty(false);
    api<HistoryEntry[]>(`/admin/clients/${c.id}/history`).then(setHistory).catch(() => {});
  }, []);

  const reload = useCallback(() => {
    api<AdminClientDetail>(`/admin/clients/${id}`)
      .then(apply)
      .catch((e) => setLoadError(e instanceof ApiError ? e.message : "Fehler beim Laden."));
  }, [id, apply]);
  useEffect(reload, [reload]);

  // UI-004: Warnung bei ungespeicherten Änderungen
  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const save = useSubmit();
  const photo = useSubmit();
  const status = useSubmit();
  const correction = useSubmit();
  const [newNumber, setNewNumber] = useState({ customer_number: "", reason: "" });

  if (loadError) {
    return (
      <Section id="ce" title="Klient">
        <p className="error" role="alert">
          {loadError}
        </p>
        <button type="button" className="link" onClick={onBack}>
          ← Zurück zur Liste
        </button>
      </Section>
    );
  }
  if (!client) return <p role="status">Wird geladen …</p>;

  const back = () => {
    if (!dirty || window.confirm("Ungespeicherte Änderungen verwerfen?")) onBack();
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const body = {
      version: client.version,
      ...toBody(form),
    };
    await save.run(async () => {
      apply(await api<AdminClientDetail>(`/admin/clients/${id}`, { method: "PATCH", body }));
    }, "Änderungen gespeichert.");
  };

  const uploadPhoto = async (file: File) => {
    const data = new FormData();
    data.append("file", file);
    await photo.run(async () => {
      apply(await api<AdminClientDetail>(`/admin/clients/${id}/photo`, { method: "PUT", form: data }));
      setPhotoKey((k) => k + 1);
    }, "Profilfoto gespeichert.");
    if (fileInput.current) fileInput.current.value = "";
  };

  return (
    <>
      <Section
        id="ce"
        title={`${client.first_name} ${client.last_name}`}
        actions={
          <button type="button" className="link" onClick={back}>
            ← Zurück zur Liste
          </button>
        }
      >
        <p className="muted">
          Kundennummer <strong>{client.customer_number}</strong> · Version {client.version}
          {!client.is_active && (
            <>
              {" "}
              · <span className="badge">archiviert seit {formatDateTime(client.archived_at)}</span>
            </>
          )}
        </p>
        <p className="muted">
          Gruppen: {client.groups.map((g) => g.name).join(", ") || "keine"} · Direkt zugeordnet:{" "}
          {client.staff.map((s) => s.display_name).join(", ") || "niemand"}
        </p>

        <form
          className="form-grid"
          onSubmit={submit}
          onChange={() => {
            setDirty(true);
            save.clear();
          }}
        >
          <ClientFields prefix="e" form={form} onChange={(v) => setForm({ ...form, ...v })} />
          <button type="submit" className="primary" disabled={save.busy || !dirty}>
            Speichern
          </button>
        </form>
        {save.feedback}
        {save.message?.text.includes("zwischenzeitlich") && (
          <button type="button" className="small" onClick={reload}>
            Aktuellen Stand laden
          </button>
        )}
      </Section>

      <Section id="ce-photo" title="Profilfoto">
        <p className="muted">
          Nur mit Einwilligung der betreuten Person bzw. ihrer Vertretung verwenden. Das Bild wird
          verkleinert und ohne Metadaten gespeichert.
        </p>
        {client.has_photo ? (
          <img
            className="photo"
            src={`/api/admin/clients/${id}/photo?v=${photoKey}`}
            alt={`Profilfoto von ${client.first_name} ${client.last_name}`}
          />
        ) : (
          <p>Kein Foto hinterlegt.</p>
        )}
        <label htmlFor="ce-file">Foto auswählen (JPG, PNG oder WebP)</label>
        <input
          id="ce-file"
          ref={fileInput}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          onChange={(e) => e.target.files?.[0] && uploadPhoto(e.target.files[0])}
        />
        {client.has_photo && (
          <button
            type="button"
            className="small spaced"
            disabled={photo.busy}
            onClick={() =>
              window.confirm("Profilfoto wirklich löschen?") &&
              photo.run(async () => {
                apply(await api<AdminClientDetail>(`/admin/clients/${id}/photo`, { method: "DELETE" }));
              }, "Profilfoto gelöscht.")
            }
          >
            Foto löschen
          </button>
        )}
        {photo.feedback}
      </Section>

      <Section id="ce-status" title="Archivierung und Kundennummer">
        <p className="muted">
          Archivierte Klienten werden Mitarbeitenden nicht mehr angezeigt. Es wird nichts gelöscht.
        </p>
        <button
          type="button"
          className="small"
          disabled={status.busy}
          onClick={() =>
            status.run(async () => {
              const action = client.is_active ? "archive" : "restore";
              apply(
                await api<AdminClientDetail>(`/admin/clients/${id}/${action}`, {
                  method: "POST",
                  body: {},
                }),
              );
            }, client.is_active ? "Klient archiviert." : "Klient reaktiviert.")
          }
        >
          {client.is_active ? "Archivieren" : "Reaktivieren"}
        </button>
        {status.feedback}

        <details className="spaced">
          <summary>Kundennummer korrigieren (nur bei Fehlern im führenden System)</summary>
          <form
            className="form-grid"
            onSubmit={async (e) => {
              e.preventDefault();
              const ok = await correction.run(async () => {
                apply(
                  await api<AdminClientDetail>(`/admin/clients/${id}/customer-number`, {
                    method: "POST",
                    body: newNumber,
                  }),
                );
              }, "Kundennummer korrigiert.");
              if (ok) setNewNumber({ customer_number: "", reason: "" });
            }}
          >
            <label htmlFor="cn-new">Neue Kundennummer</label>
            <input
              id="cn-new"
              value={newNumber.customer_number}
              onChange={(e) => setNewNumber({ ...newNumber, customer_number: e.target.value })}
              required
            />
            <label htmlFor="cn-reason">Begründung (mind. 10 Zeichen, wird protokolliert)</label>
            <input
              id="cn-reason"
              value={newNumber.reason}
              onChange={(e) => setNewNumber({ ...newNumber, reason: e.target.value })}
              required
              minLength={10}
            />
            <button type="submit" className="primary" disabled={correction.busy}>
              Kundennummer ändern
            </button>
          </form>
          {correction.feedback}
        </details>
      </Section>

      <Section id="ce-history" title="Änderungsverlauf">
        {history.length === 0 && <p className="muted">Keine Einträge.</p>}
        <ol className="history">
          {history.map((h) => (
            <li key={h.id}>
              <div className="history-head">
                <strong>{formatDateTime(h.changed_at)}</strong> · {SOURCE_LABELS[h.source] ?? h.source}
                {h.changed_by_name ? ` · ${h.changed_by_name}` : ""}
              </div>
              {h.reason && <div className="muted">Begründung: {h.reason}</div>}
              <ul>
                {Object.entries(h.changes).map(([field, [oldValue, newValue]]) => (
                  <li key={field}>
                    {FIELD_LABELS[field] ?? field}: {formatValue(oldValue)} → {formatValue(newValue)}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ol>
      </Section>
    </>
  );
}
