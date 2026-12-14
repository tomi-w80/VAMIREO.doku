import { Fragment, useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError, formatDateTime, type AdminClient, type Group } from "../../api";
import { Section, useSubmit } from "./common";

type Staff = { id: string; username: string; display_name: string };
type Department = { id: string; name: string; is_active: boolean };
type Kind = "user-group" | "client-group" | "user-client";
type Assignment = {
  id: string;
  kind: Kind;
  user_id?: string | null;
  client_id?: string | null;
  group_id?: string | null;
  valid_from: string;
};
type Tab = "groups" | Kind;
type Field = "user_id" | "client_id" | "group_id";

const TABS: { id: Tab; label: string }[] = [
  { id: "groups", label: "Gruppen" },
  { id: "user-group", label: "Mitarbeiter / Gruppe" },
  { id: "client-group", label: "Klient / Gruppe" },
  { id: "user-client", label: "Mitarbeiter / Klient (direkt)" },
];

/**
 * Je Art: nach welcher Seite gegliedert wird („anchor“) und welche Seite mehrfach
 * ausgewählt werden kann („many“). So bleiben auch 300+ Klienten überschaubar.
 */
const KIND_SHAPE: Record<Kind, { anchor: Field; many: Field }> = {
  "user-group": { anchor: "group_id", many: "user_id" },
  "client-group": { anchor: "group_id", many: "client_id" },
  "user-client": { anchor: "user_id", many: "client_id" },
};
const FIELD_LABEL: Record<Field, string> = {
  user_id: "Mitarbeiter",
  client_id: "Klient",
  group_id: "Gruppe",
};
const ALL_LABEL: Record<Field, string> = {
  user_id: "Alle Mitarbeiter",
  client_id: "Alle Klienten",
  group_id: "Alle Gruppen",
};
const PAGE = 200;

type Data = {
  groups: Group[];
  clients: AdminClient[];
  staff: Staff[];
  assignments: Assignment[];
  departments: Department[];
};

const collator = new Intl.Collator("de");

/** Alle Klienten seitenweise laden (Server liefert höchstens 1000 je Abruf). */
async function fetchAllClients(): Promise<AdminClient[]> {
  const all: AdminClient[] = [];
  for (let offset = 0; ; offset += 1000) {
    const page = await api<AdminClient[]>(`/admin/clients?limit=1000&offset=${offset}`);
    all.push(...page);
    if (page.length < 1000) return all;
  }
}
const norm = (s: string) => s.toLocaleLowerCase("de");

export function AdminOrg() {
  const [data, setData] = useState<Data>({
    groups: [],
    clients: [],
    staff: [],
    assignments: [],
    departments: [],
  });
  const [tab, setTab] = useState<Tab>("groups");
  const [anchorFilter, setAnchorFilter] = useState("");

  const reload = useCallback(() => {
    void Promise.all([
      api<Group[]>("/admin/groups"),
      fetchAllClients(),
      api<Staff[]>("/admin/staff"),
      api<Assignment[]>("/admin/assignments"),
      api<Department[]>("/admin/departments"),
    ])
      .then(([groups, clients, staff, assignments, departments]) =>
        setData({ groups, clients, staff, assignments, departments }),
      )
      .catch(() => {});
  }, []);
  useEffect(reload, [reload]);

  const show = (kind: Kind, anchorId: string) => {
    setAnchorFilter(anchorId);
    setTab(kind);
  };

  return (
    <Section id="adm-org" title="Gruppen & Zuordnungen">
      <div className="akte-tabs" role="tablist" aria-label="Bereiche von Gruppen & Zuordnungen">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            id={`org-tab-${t.id}`}
            aria-selected={tab === t.id}
            aria-controls="org-panel"
            className="akte-tab"
            onClick={() => {
              setAnchorFilter("");
              setTab(t.id);
            }}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id="org-panel" aria-labelledby={`org-tab-${tab}`} className="akte-panel">
        {tab === "groups" ? (
          <GroupsPanel data={data} reload={reload} onShow={show} />
        ) : (
          <AssignmentPanel
            key={`${tab}-${anchorFilter}`}
            kind={tab}
            data={data}
            reload={reload}
            initialAnchor={anchorFilter}
          />
        )}
      </div>
    </Section>
  );
}

// ------------------------------------------------------------------ Gruppen

function GroupsPanel({
  data,
  reload,
  onShow,
}: {
  data: Data;
  reload: () => void;
  onShow: (kind: Kind, groupId: string) => void;
}) {
  const { groups, departments, assignments } = data;
  const groupForm = useSubmit(reload);
  const [group, setGroup] = useState({ name: "", department_id: "" });
  const activeDepartments = departments.filter((d) => d.is_active);
  const count = (kind: Kind, groupId: string) =>
    assignments.filter((a) => a.kind === kind && a.group_id === groupId).length;
  const sorted = [...groups].sort(
    (a, b) => Number(b.is_active) - Number(a.is_active) || collator.compare(a.name, b.name),
  );

  return (
    <>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th scope="col">Gruppe</th>
              <th scope="col">Fachbereich der Gruppe</th>
              <th scope="col">Mitarbeiter</th>
              <th scope="col">Klienten</th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((g) => (
              <tr key={g.id}>
                <td>
                  <strong>{g.name}</strong>
                  {!g.is_active && <span className="badge">inaktiv</span>}
                </td>
                <td>
                  <label htmlFor={`gdep-${g.id}`} className="sr-only">
                    Fachbereich von {g.name}
                  </label>
                  <select
                    id={`gdep-${g.id}`}
                    value={g.department_id}
                    disabled={groupForm.busy}
                    onChange={(e) =>
                      groupForm.run(
                        () =>
                          api(`/admin/groups/${g.id}`, {
                            method: "PATCH",
                            body: { department_id: e.target.value },
                          }),
                        `Fachbereich von „${g.name}“ geändert.`,
                      )
                    }
                  >
                    {departments
                      .filter((d) => d.is_active || d.id === g.department_id)
                      .map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.name}
                          {!d.is_active ? " (deaktiviert)" : ""}
                        </option>
                      ))}
                  </select>
                </td>
                <td>
                  <button
                    type="button"
                    className="link"
                    aria-label={`Mitarbeiter der Gruppe ${g.name} anzeigen`}
                    onClick={() => onShow("user-group", g.id)}
                  >
                    {count("user-group", g.id)}
                  </button>
                </td>
                <td>
                  <button
                    type="button"
                    className="link"
                    aria-label={`Klienten der Gruppe ${g.name} anzeigen`}
                    onClick={() => onShow("client-group", g.id)}
                  >
                    {count("client-group", g.id)}
                  </button>
                </td>
              </tr>
            ))}
            {groups.length === 0 && (
              <tr>
                <td colSpan={4} className="muted">
                  Noch keine Gruppen.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <h3>Neue Gruppe</h3>
      <form
        className="form-grid"
        onSubmit={async (e) => {
          e.preventDefault();
          if (
            await groupForm.run(
              () => api("/admin/groups", { method: "POST", body: group }),
              `Gruppe „${group.name}“ angelegt.`,
            )
          )
            setGroup({ name: "", department_id: "" });
        }}
      >
        <label htmlFor="g-name">Gruppenname</label>
        <input
          id="g-name"
          value={group.name}
          onChange={(e) => setGroup({ ...group, name: e.target.value })}
          required
        />
        <label htmlFor="g-dep">Fachbereich der Gruppe</label>
        <select
          id="g-dep"
          value={group.department_id}
          onChange={(e) => setGroup({ ...group, department_id: e.target.value })}
          required
        >
          <option value="">– bitte wählen –</option>
          {activeDepartments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </select>
        {activeDepartments.length === 0 && (
          <p className="muted">
            Es sind noch keine Fachbereiche angelegt – bitte zuerst unter VAMIREO.doku → Kataloge →
            Fachbereiche anlegen.
          </p>
        )}
        <button type="submit" className="primary" disabled={groupForm.busy}>
          Gruppe anlegen
        </button>
      </form>
      {groupForm.feedback}
    </>
  );
}

// ------------------------------------------------------------- Zuordnungen

function AssignmentPanel({
  kind,
  data,
  reload,
  initialAnchor,
}: {
  kind: Kind;
  data: Data;
  reload: () => void;
  initialAnchor: string;
}) {
  const { anchor, many } = KIND_SHAPE[kind];
  const [anchorId, setAnchorId] = useState(initialAnchor);
  const [search, setSearch] = useState("");
  const [limit, setLimit] = useState(PAGE);
  const [adding, setAdding] = useState(false);
  const action = useSubmit(reload);

  const names = useMemo(() => {
    const m = new Map<string, string>();
    for (const s of data.staff) m.set(s.id, s.display_name);
    for (const g of data.groups) m.set(g.id, g.name);
    for (const c of data.clients)
      m.set(c.id, `${c.last_name}, ${c.first_name} (${c.customer_number})`);
    return m;
  }, [data]);
  const name = (field: Field, id?: string | null) =>
    (id && names.get(id)) ?? (field === "client_id" ? "(archiviert)" : "?");

  const anchorOptions = useMemo(() => options(anchor, data), [anchor, data]);

  const q = norm(search.trim());
  const rows = data.assignments
    .filter((a) => a.kind === kind && (!anchorId || a[anchor] === anchorId))
    .map((a) => ({ a, anchorName: name(anchor, a[anchor]), manyName: name(many, a[many]) }))
    .filter((r) => !q || norm(`${r.anchorName} ${r.manyName}`).includes(q))
    .sort(
      (x, y) =>
        collator.compare(x.anchorName, y.anchorName) || collator.compare(x.manyName, y.manyName),
    );
  const perAnchor = new Map<string, number>();
  for (const r of rows) {
    const key = r.a[anchor] ?? "";
    perAnchor.set(key, (perAnchor.get(key) ?? 0) + 1);
  }

  const visible = rows.slice(0, limit);
  const filterId = `org-filter-${kind}`;

  return (
    <>
      <div className="row-between">
        <div className="filter-inline">
          <label htmlFor={filterId} className="sr-only">
            Nach {FIELD_LABEL[anchor]} filtern
          </label>
          <select id={filterId} value={anchorId} onChange={(e) => setAnchorId(e.target.value)}>
            <option value="">{ALL_LABEL[anchor]}</option>
            {anchorOptions.map(([id, label]) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
          <label htmlFor={`${filterId}-q`} className="sr-only">
            Zuordnungen durchsuchen
          </label>
          <input
            id={`${filterId}-q`}
            type="search"
            placeholder="Name oder Kundennummer"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setLimit(PAGE);
            }}
          />
        </div>
        {!adding && (
          <button type="button" className="small" onClick={() => setAdding(true)}>
            + Zuordnungen anlegen
          </button>
        )}
      </div>

      {adding && (
        <BulkAssign
          kind={kind}
          data={data}
          initialAnchor={anchorId}
          onClose={() => setAdding(false)}
          onDone={reload}
        />
      )}
      {action.feedback}

      <p className="muted" role="status">
        {rows.length} {rows.length === 1 ? "Zuordnung" : "Zuordnungen"}
        {rows.length > visible.length && `, davon ${visible.length} angezeigt`}
      </p>
      {rows.length > 0 && (
        <div className="table-wrap">
          <table className="grouped">
            <thead>
              <tr>
                <th scope="col">{FIELD_LABEL[many]}</th>
                <th scope="col">seit</th>
                <th scope="col">
                  <span className="sr-only">Aktion</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.map((r, i) => (
                <Fragment key={r.a.id}>
                  {(i === 0 || visible[i - 1].a[anchor] !== r.a[anchor]) && (
                    <tr className="group-row">
                      <th scope="colgroup" colSpan={3}>
                        {r.anchorName}{" "}
                        <span className="muted">
                          ({perAnchor.get(r.a[anchor] ?? "")})
                        </span>
                      </th>
                    </tr>
                  )}
                  <tr>
                    <td>{r.manyName}</td>
                    <td className="small-text">{formatDateTime(r.a.valid_from)}</td>
                    <td className="actions">
                      <button
                        type="button"
                        className="small"
                        disabled={action.busy}
                        aria-label={`Zuordnung ${r.manyName} – ${r.anchorName} beenden`}
                        onClick={() => {
                          if (!window.confirm(`Zuordnung „${r.manyName}“ – „${r.anchorName}“ beenden?`))
                            return;
                          void action.run(
                            () => api(`/admin/assignments/${kind}/${r.a.id}/end`, { method: "POST" }),
                            "Zuordnung beendet (bleibt in der Historie erhalten).",
                          );
                        }}
                      >
                        Beenden
                      </button>
                    </td>
                  </tr>
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {rows.length > visible.length && (
        <button type="button" className="small" onClick={() => setLimit(limit + PAGE)}>
          Weitere {Math.min(PAGE, rows.length - visible.length)} anzeigen
        </button>
      )}
    </>
  );
}

function options(field: Field, data: Data): [string, string][] {
  if (field === "user_id")
    return data.staff
      .map((s): [string, string] => [s.id, `${s.display_name} (${s.username})`])
      .sort((a, b) => collator.compare(a[1], b[1]));
  if (field === "client_id")
    return data.clients
      .filter((c) => c.is_active)
      .map((c): [string, string] => [c.id, `${c.last_name}, ${c.first_name} (${c.customer_number})`])
      .sort((a, b) => collator.compare(a[1], b[1]));
  return data.groups
    .filter((g) => g.is_active)
    .map((g): [string, string] => [g.id, g.name])
    .sort((a, b) => collator.compare(a[1], b[1]));
}

/** Eine Gruppe (bzw. einen Mitarbeiter) wählen und beliebig viele Einträge auf einmal zuordnen. */
export function BulkAssign({
  kind,
  data,
  initialAnchor,
  onClose,
  onDone,
}: {
  kind: Kind;
  data: Data;
  initialAnchor: string;
  onClose: () => void;
  onDone: () => void;
}) {
  const { anchor, many } = KIND_SHAPE[kind];
  const [anchorId, setAnchorId] = useState(initialAnchor);
  const [search, setSearch] = useState("");
  // Nach einem gruppenweisen Import: nur Einträge zeigen, die noch keiner Gruppe angehören
  const groupKind = anchor === "group_id";
  const [onlyFree, setOnlyFree] = useState(false);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: number; failed: string[] } | null>(null);

  const assigned = useMemo(
    () =>
      new Set(
        data.assignments
          .filter((a) => a.kind === kind && a[anchor] === anchorId)
          .map((a) => a[many] as string),
      ),
    [data.assignments, kind, anchor, many, anchorId],
  );
  const inAnyGroup = useMemo(
    () => new Set(data.assignments.filter((a) => a.kind === kind).map((a) => a[many] as string)),
    [data.assignments, kind, many],
  );
  const q = norm(search.trim());
  const candidates = options(many, data).filter(
    ([id, label]) =>
      !assigned.has(id) && (!onlyFree || !inAnyGroup.has(id)) && (!q || norm(label).includes(q)),
  );
  const allShownSelected = candidates.length > 0 && candidates.every(([id]) => selected.has(id));

  const toggle = (id: string) => {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(next);
  };

  const submit = async () => {
    setBusy(true);
    setResult(null);
    let ok = 0;
    const failed: string[] = [];
    const labels = new Map(options(many, data));
    for (const id of selected) {
      try {
        await api("/admin/assignments", {
          method: "POST",
          body: { kind, [anchor]: anchorId, [many]: id },
        });
        ok += 1;
      } catch (e) {
        failed.push(`${labels.get(id) ?? id}: ${e instanceof ApiError ? e.message : "Fehler"}`);
      }
    }
    setBusy(false);
    setSelected(new Set());
    setResult({ ok, failed });
    onDone();
  };

  return (
    <div className="add-contact form-grid bulk-assign">
      <label htmlFor="bulk-anchor">{FIELD_LABEL[anchor]}</label>
      <select
        id="bulk-anchor"
        value={anchorId}
        onChange={(e) => {
          setAnchorId(e.target.value);
          setSelected(new Set());
          setResult(null);
        }}
      >
        <option value="">– bitte wählen –</option>
        {options(anchor, data).map(([id, label]) => (
          <option key={id} value={id}>
            {label}
          </option>
        ))}
      </select>

      {anchorId && (
        <fieldset>
          <legend>
            {many === "client_id" ? "Klienten" : "Mitarbeiter"} hinzufügen{" "}
            <span className="muted">({selected.size} ausgewählt)</span>
          </legend>
          <label htmlFor="bulk-q" className="sr-only">
            Auswahl durchsuchen
          </label>
          <input
            id="bulk-q"
            type="search"
            placeholder="Name oder Kundennummer"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          {groupKind && (
            <label className="checkbox">
              <input
                type="checkbox"
                checked={onlyFree}
                onChange={(e) => {
                  setOnlyFree(e.target.checked);
                  setSelected(new Set());
                }}
              />
              Nur {many === "client_id" ? "Klienten" : "Mitarbeiter"} ohne Gruppe (nicht zugeordnet)
            </label>
          )}
          <label className="checkbox">
            <input
              type="checkbox"
              checked={allShownSelected}
              disabled={candidates.length === 0}
              onChange={() => {
                const next = new Set(selected);
                for (const [id] of candidates) {
                  if (allShownSelected) next.delete(id);
                  else next.add(id);
                }
                setSelected(next);
              }}
            />
            Alle angezeigten auswählen ({candidates.length})
          </label>
          <ul className="pick-list" aria-label="Auswahlliste">
            {candidates.map(([id, label]) => (
              <li key={id}>
                <label className="checkbox">
                  <input type="checkbox" checked={selected.has(id)} onChange={() => toggle(id)} />
                  {label}
                </label>
              </li>
            ))}
            {candidates.length === 0 && (
              <li className="muted">
                {onlyFree
                  ? "Keine Einträge ohne Gruppe."
                  : "Keine weiteren Einträge – alle sind bereits zugeordnet."}
              </li>
            )}
          </ul>
        </fieldset>
      )}

      <div className="button-row">
        <button
          type="button"
          className="primary"
          disabled={busy || !anchorId || selected.size === 0}
          onClick={() => void submit()}
        >
          {busy
            ? "Wird gespeichert …"
            : `${selected.size} ${selected.size === 1 ? "Zuordnung" : "Zuordnungen"} anlegen`}
        </button>
        <button type="button" className="small" onClick={onClose}>
          Schließen
        </button>
      </div>
      {result && result.ok > 0 && (
        <p className="success" role="status">
          {result.ok} {result.ok === 1 ? "Zuordnung" : "Zuordnungen"} angelegt.
        </p>
      )}
      {result && result.failed.length > 0 && (
        <div className="error" role="alert">
          {result.failed.length} nicht angelegt:
          <ul>
            {result.failed.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
