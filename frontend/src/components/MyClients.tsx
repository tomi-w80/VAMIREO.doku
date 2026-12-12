import { useCallback, useEffect, useMemo, useState } from "react";
import {
  api,
  ApiError,
  formatDate,
  todayIso,
  type ClientCard,
  type ClientOverview,
} from "../api";
import {
  IconCake,
  IconCalendar,
  IconClients,
  IconCatalog,
  IconClock,
  IconGrid,
  IconHint,
  IconNewDoc,
  IconSearch,
  IconStar,
} from "./Icons";

type Props = {
  /** Kennung des angemeldeten Benutzers – trennt „Zuletzt geöffnet“ je Person auf einem Gerät. */
  userId: string;
  onOpen: (id: string) => void;
  onNewDoc: (clientId: string) => void;
};

type Filter = "all" | "favorites" | "recent" | "due" | "hints" | "birthdays";
type ViewMode = "grid" | "list";

const RECENT_MAX = 12;
const recentKey = (userId: string) => `vamireo.recent.${userId}`;

function readRecent(userId: string): string[] {
  try {
    const parsed: unknown = JSON.parse(window.localStorage.getItem(recentKey(userId)) ?? "[]");
    return Array.isArray(parsed) ? parsed.filter((x): x is string => typeof x === "string") : [];
  } catch {
    return [];
  }
}

/** Merkt sich nur die Kennung des geöffneten Klienten (kein Name) im Browser dieses Geräts. */
export function rememberClient(userId: string, clientId: string): void {
  try {
    const next = [clientId, ...readRecent(userId).filter((id) => id !== clientId)];
    window.localStorage.setItem(recentKey(userId), JSON.stringify(next.slice(0, RECENT_MAX)));
  } catch {
    // Speicher nicht verfügbar – „Zuletzt geöffnet“ bleibt dann leer.
  }
}

function daysBetween(fromIso: string, toIso: string): number {
  return Math.round((Date.parse(`${toIso}T00:00:00Z`) - Date.parse(`${fromIso}T00:00:00Z`)) / 86400000);
}

/** „Heute“, „Gestern“, „vor 3 Tagen“ oder Datum – mit passender Farbkennung. */
export function lastDocLabel(date: string | null, today: string): { text: string; tone: string } {
  if (!date) return { text: "noch keine", tone: "none" };
  const days = daysBetween(date, today);
  if (days <= 0) return { text: "Heute", tone: "today" };
  if (days === 1) return { text: "Gestern", tone: "recent" };
  if (days <= 6) return { text: `vor ${days} Tagen`, tone: "older" };
  return { text: formatDate(date), tone: "old" };
}

export function birthdayLabel(b: NonNullable<ClientCard["birthday"]>): string {
  if (b.days === 0) return `Geburtstag heute (${b.age})`;
  if (b.days === 1) return `Geburtstag morgen (wird ${b.age})`;
  if (b.days > 1) return `Geburtstag in ${b.days} Tagen (wird ${b.age})`;
  if (b.days === -1) return `Geburtstag gestern (${b.age})`;
  return `Geburtstag vor ${-b.days} Tagen (${b.age})`;
}

function ClientPhoto({ client, size }: { client: ClientCard; size: number }) {
  const style = { width: size, height: size, fontSize: Math.round(size * 0.36) };
  return client.photo_version ? (
    <img
      className="client-photo"
      style={style}
      src={`/api/clients/${client.id}/photo?v=${encodeURIComponent(client.photo_version)}`}
      alt=""
      width={size}
      height={size}
      loading="lazy"
    />
  ) : (
    // Platzhalter ohne Foto: Initialen
    <span className="client-photo client-photo--placeholder" style={style} aria-hidden="true">
      {(client.first_name[0] ?? "") + (client.last_name[0] ?? "")}
    </span>
  );
}

export function MyClients({ userId, onOpen, onNewDoc }: Props) {
  const [data, setData] = useState<ClientOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Filter>("all");
  const [groupId, setGroupId] = useState("");
  const [mode, setMode] = useState<ViewMode>(() => {
    try {
      return window.localStorage.getItem("vamireo.clients.view") === "list" ? "list" : "grid";
    } catch {
      return "grid";
    }
  });
  const recent = useMemo(() => readRecent(userId), [userId]);
  const today = todayIso();

  const load = useCallback(() => {
    api<ClientOverview>("/clients/overview")
      .then((d) => {
        setData(d);
        setError(null);
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Fehler beim Laden."));
  }, []);
  useEffect(load, [load]);

  const switchMode = (next: ViewMode) => {
    setMode(next);
    try {
      window.localStorage.setItem("vamireo.clients.view", next);
    } catch {
      // gilt dann nur bis zum Neuladen
    }
  };

  const toggleFavorite = async (client: ClientCard) => {
    const favorite = !client.favorite;
    const patch = (value: boolean) =>
      setData((d) =>
        d && { ...d, clients: d.clients.map((c) => (c.id === client.id ? { ...c, favorite: value } : c)) },
      );
    patch(favorite); // sofort anzeigen, bei Fehler zurücknehmen
    try {
      await api(`/clients/${client.id}/favorite`, { method: favorite ? "PUT" : "DELETE" });
    } catch {
      patch(!favorite);
      setError("Der Favorit konnte nicht gespeichert werden.");
    }
  };

  const all = useMemo(() => data?.clients ?? [], [data]);
  const counts = useMemo(
    () => ({
      favorites: all.filter((c) => c.favorite).length,
      due: all.filter((c) => c.due_documents > 0).length,
      hints: all.filter((c) => c.open_drafts > 0).length,
      birthdays: all.filter((c) => c.birthday).length,
    }),
    [all],
  );
  const departments = useMemo(
    () => [...new Set(all.map((c) => c.department).filter((d): d is string => !!d))].sort(),
    [all],
  );

  const shown = useMemo(() => {
    const q = query.trim().toLocaleLowerCase("de");
    let list = all.filter((c) => {
      if (groupId && !c.groups.some((g) => g.id === groupId)) return false;
      if (q && !`${c.first_name} ${c.last_name} ${c.last_name}, ${c.first_name} ${c.customer_number}`.toLocaleLowerCase("de").includes(q))
        return false;
      switch (filter) {
        case "favorites":
          return c.favorite;
        case "recent":
          return recent.includes(c.id);
        case "due":
          return c.due_documents > 0;
        case "hints":
          return c.open_drafts > 0;
        case "birthdays":
          return !!c.birthday;
        default:
          return true;
      }
    });
    if (filter === "recent") {
      list = [...list].sort((a, b) => recent.indexOf(a.id) - recent.indexOf(b.id));
    } else if (filter === "birthdays") {
      list = [...list].sort((a, b) => a.birthday!.days - b.birthday!.days);
    } else {
      // Favoriten zuerst, sonst alphabetisch (Reihenfolge des Servers)
      list = [...list].sort((a, b) => Number(b.favorite) - Number(a.favorite));
    }
    return list;
  }, [all, query, filter, groupId, recent]);

  const open = (id: string) => {
    rememberClient(userId, id);
    onOpen(id);
  };

  const summary: { id: Filter; title: string; text: string; count: number; icon: JSX.Element; tone: string }[] = [
    { id: "due", title: "Fällig", text: "Dokumente der Klientenakte", count: counts.due, icon: <IconCalendar size={24} />, tone: "due" },
    { id: "hints", title: "Offene Hinweise", text: "Nicht abgeschlossene Entwürfe", count: counts.hints, icon: <IconHint size={24} />, tone: "hints" },
    { id: "birthdays", title: "Geburtstage", text: "14 Tage voraus, 7 zurück", count: counts.birthdays, icon: <IconCake size={24} />, tone: "birthdays" },
    { id: "favorites", title: "Favoriten", text: "Schneller Zugriff", count: counts.favorites, icon: <IconStar size={24} />, tone: "favorites" },
  ];

  const badges = (c: ClientCard) => (
    <>
      {c.birthday && (
        <span className="mc-badge mc-badge--birthday">
          <IconCake size={16} /> {birthdayLabel(c.birthday)}
        </span>
      )}
      {c.due_documents > 0 && (
        <span className="mc-badge mc-badge--due">
          <IconCalendar size={16} /> {c.due_documents === 1 ? "1 Dokument fällig" : `${c.due_documents} Dokumente fällig`}
        </span>
      )}
      {c.open_drafts > 0 && (
        <span className="mc-badge mc-badge--hint">
          <IconHint size={16} /> {c.open_drafts === 1 ? "1 Entwurf offen" : `${c.open_drafts} Entwürfe offen`}
        </span>
      )}
    </>
  );

  const star = (c: ClientCard) => (
    <button
      type="button"
      className={`mc-star${c.favorite ? " mc-star--on" : ""}`}
      aria-pressed={c.favorite}
      aria-label={`Favorit: ${c.first_name} ${c.last_name}`}
      title={c.favorite ? "Aus den Favoriten entfernen" : "Zu den Favoriten hinzufügen"}
      onClick={() => void toggleFavorite(c)}
    >
      <IconStar size={24} filled={c.favorite} />
    </button>
  );

  const department = (c: ClientCard) =>
    c.department && (
      <span className={`mc-dep mc-dep--${departments.indexOf(c.department) % 5}`}>{c.department}</span>
    );

  const lastDoc = (c: ClientCard) => {
    const label = lastDocLabel(c.last_documentation, today);
    return <span className={`mc-last mc-last--${label.tone}`}>{label.text}</span>;
  };

  const chip = (id: Filter, label: string, icon?: JSX.Element) => (
    <button type="button" className="mc-chip" aria-pressed={filter === id} onClick={() => setFilter(id)}>
      {icon}
      {label}
    </button>
  );

  return (
    <section className="mc" aria-labelledby="my-clients">
      <header className="mc-head">
        <span className="mc-head-icon" aria-hidden="true">
          <IconClients size={30} />
        </span>
        <div>
          <h2 id="my-clients">Meine Klienten</h2>
          <p className="muted">
            {data ? (all.length === 1 ? "1 zugeordneter Klient" : `${all.length} zugeordnete Klienten`) : " "}
          </p>
        </div>
      </header>

      <div className="mc-summary">
        {summary.map((s) => (
          <button
            key={s.id}
            type="button"
            className={`mc-tile mc-tile--${s.tone}`}
            aria-pressed={filter === s.id}
            onClick={() => setFilter(filter === s.id ? "all" : s.id)}
          >
            <span className="mc-tile-icon" aria-hidden="true">
              {s.icon}
            </span>
            <span className="mc-tile-text">
              <strong>{s.title}</strong>
              <span>{s.text}</span>
            </span>
            <span className="mc-tile-count">{s.count}</span>
          </button>
        ))}
      </div>

      <div className="mc-search">
        <IconSearch size={22} />
        <label htmlFor="client-search" className="sr-only">
          Suche nach Name oder Kundennummer
        </label>
        <input
          id="client-search"
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Name oder Kundennummer suchen …"
        />
      </div>

      <div className="mc-filters">
        <div className="mc-chips" role="group" aria-label="Klienten filtern">
          {chip("all", `Alle (${all.length})`)}
          {chip("favorites", `Favoriten (${counts.favorites})`, <IconStar size={18} />)}
          {chip("recent", "Zuletzt geöffnet", <IconClock size={18} />)}
          <label htmlFor="mc-group" className="sr-only">
            Gruppe
          </label>
          <select id="mc-group" className="mc-group" value={groupId} onChange={(e) => setGroupId(e.target.value)}>
            <option value="">Alle Gruppen</option>
            {data?.groups.map((g) => (
              <option key={g.id} value={g.id}>
                {g.name}
              </option>
            ))}
          </select>
        </div>
        <div className="mc-view" role="group" aria-label="Ansicht">
          <button type="button" aria-pressed={mode === "grid"} aria-label="Kachelansicht" title="Kachelansicht" onClick={() => switchMode("grid")}>
            <IconGrid size={20} />
          </button>
          <button type="button" aria-pressed={mode === "list"} aria-label="Listenansicht" title="Listenansicht" onClick={() => switchMode("list")}>
            <IconCatalog size={20} />
          </button>
        </div>
      </div>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {data === null && !error && <p role="status">Wird geladen …</p>}
      {data && (
        <p className="sr-only" role="status">
          {shown.length} von {all.length} Klienten angezeigt
        </p>
      )}
      {data && shown.length === 0 && (
        <p className="muted mc-empty">
          {all.length === 0
            ? "Ihnen sind derzeit keine Klienten zugeordnet."
            : filter === "favorites" && !query && !groupId
              ? "Noch keine Favoriten. Mit dem Stern an einem Klienten legen Sie fest, wen Sie zuerst sehen."
              : filter === "recent" && !query && !groupId
                ? "Auf diesem Gerät wurde noch kein Klient geöffnet."
                : "Keine Treffer."}
        </p>
      )}

      {mode === "grid" && shown.length > 0 && (
        <ul className="mc-grid">
          {shown.map((c) => (
            <li key={c.id} className="mc-card">
              <div className="mc-card-top">
                <button type="button" className="mc-open" onClick={() => open(c.id)}>
                  <ClientPhoto client={c} size={84} />
                  <span className="mc-id">
                    <span className="mc-name">
                      {c.first_name} {c.last_name}
                    </span>
                    <span className="mc-number">Kundennr. {c.customer_number}</span>
                  </span>
                </button>
                {star(c)}
              </div>
              <div className="mc-tags">
                {department(c)}
                {badges(c)}
              </div>
              <div className="mc-card-foot">
                <span className="mc-lastdoc">
                  <IconCalendar size={18} /> Letzte Dokumentation: {lastDoc(c)}
                </span>
                <button
                  type="button"
                  className="primary mc-new"
                  aria-label={`Dokumentation erstellen: ${c.first_name} ${c.last_name}`}
                  onClick={() => onNewDoc(c.id)}
                >
                  <IconNewDoc size={18} /> Dokumentation erstellen
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}

      {mode === "list" && shown.length > 0 && (
        <div className="table-wrap mc-list">
          <table>
            <thead>
              <tr>
                <th scope="col">
                  <span className="sr-only">Favorit</span>
                </th>
                <th scope="col">Klient</th>
                <th scope="col">Fachbereich</th>
                <th scope="col">Letzte Dokumentation</th>
                <th scope="col">Hinweise</th>
                <th scope="col">
                  <span className="sr-only">Aktionen</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {shown.map((c) => (
                <tr key={c.id}>
                  <td>{star(c)}</td>
                  <td>
                    <button type="button" className="mc-open mc-open--row" onClick={() => open(c.id)}>
                      <ClientPhoto client={c} size={40} />
                      <span className="mc-id">
                        <span className="mc-name">
                          {c.last_name}, {c.first_name}
                        </span>
                        <span className="mc-number">Kundennr. {c.customer_number}</span>
                      </span>
                    </button>
                  </td>
                  <td>{department(c) || "–"}</td>
                  <td>{lastDoc(c)}</td>
                  <td>
                    <div className="mc-tags">{badges(c)}</div>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="small"
                      aria-label={`Dokumentation erstellen: ${c.first_name} ${c.last_name}`}
                      onClick={() => onNewDoc(c.id)}
                    >
                      Dokumentation erstellen
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
