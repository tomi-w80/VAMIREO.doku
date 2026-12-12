import { useCallback, useEffect, useState } from "react";
import {
  api,
  DOC_TYPE_LABELS,
  formatDate,
  type ClientCard,
  type ClientOverview,
  type DocSummary,
  type DocType,
  type Me,
} from "../api";
import { rememberProfile } from "../offline/store";
import { useOnline } from "../offline/useOnline";
import { Section } from "./admin/common";
import { QuickNote } from "./QuickNote";
import { DocCard } from "./docs/DocCard";
import {
  IconCake,
  IconCalendar,
  IconCare,
  IconClients,
  IconDocs,
  IconGroup,
  IconHint,
  IconMeasure,
  IconStar,
} from "./Icons";
import { rememberClient } from "./MyClients";

export type Reminder = {
  kind: "review" | "expired";
  date: string;
  days: number;
  title: string;
  client_id: string;
  client_name: string;
};

/** „heute“, „in 3 Tagen“, „seit 2 Tagen überfällig“ */
export function dueLabel(r: Pick<Reminder, "kind" | "days">): string {
  if (r.kind === "expired") return r.days === -1 ? "seit gestern abgelaufen" : `seit ${-r.days} Tagen abgelaufen`;
  if (r.days === 0) return "heute";
  if (r.days === 1) return "morgen";
  if (r.days > 1) return `in ${r.days} Tagen`;
  return r.days === -1 ? "seit gestern überfällig" : `seit ${-r.days} Tagen überfällig`;
}

const longDate = () =>
  new Intl.DateTimeFormat("de-DE", { weekday: "long", day: "numeric", month: "long", timeZone: "Europe/Berlin" }).format(new Date());

type Props = {
  me: Me;
  onOpenDoc: (id: string) => void;
  onNewDoc: (docType: DocType) => void;
  onSearch: (q: string) => void;
  onOpenClients: () => void;
  onOpenClient: (id: string) => void;
  onOpenDrafts: () => void;
};

/**
 * Übersicht als Dashboard (UI-003): Begrüßung und Kennzahlen, neue Dokumentation, Termine
 * (derzeit Wiedervorlagen), Aufgaben (offene Entwürfe), letzte Ereignisse, Favoriten.
 */
export function Home({ me, onOpenDoc, onNewDoc, onSearch, onOpenClients, onOpenClient, onOpenDrafts }: Props) {
  const [drafts, setDrafts] = useState<DocSummary[] | null>(null);
  const [recent, setRecent] = useState<DocSummary[]>([]);
  const [clients, setClients] = useState<ClientCard[]>([]);
  const [reminders, setReminders] = useState<Reminder[] | null>(null);
  const [query, setQuery] = useState("");
  const online = useOnline();

  const reload = useCallback(() => {
    api<DocSummary[]>("/documentations?status=draft&author=me&limit=20").then(setDrafts).catch(() => setDrafts([]));
    api<DocSummary[]>("/documentations?status=finalized&limit=5").then(setRecent).catch(() => {});
  }, []);
  useEffect(() => {
    reload();
    api<ClientOverview>("/clients/overview")
      .then((o) => {
        setClients(o.clients);
        // Für die Schnelldokumentation ohne Verbindung: eigene Klienten verschlüsselt merken
        void rememberProfile({
          user_id: me.id,
          display_name: me.display_name,
          organization_name: me.organization_name,
          clients: o.clients.map((c) => ({
            id: c.id,
            name: `${c.last_name}, ${c.first_name}`,
            customer_number: c.customer_number,
          })),
        }).catch(() => {});
      })
      .catch(() => {});
    api<Reminder[]>("/me/reminders")
      .then(setReminders)
      .catch(() => setReminders([]));
  }, [reload, me.id, me.display_name, me.organization_name]);
  const favorites = clients.filter((c) => c.favorite);
  const birthdays = clients.filter((c) => c.birthday);
  const openClient = (id: string) => {
    rememberClient(me.id, id);
    onOpenClient(id);
  };

  return (
    <div className="dash">
      <p className="dash-date">{longDate()}</p>

      <div className="dash-top">
        <section className="dash-hello" aria-labelledby="home">
          <h2 id="home">Guten Tag, {me.display_name}</h2>
          {me.organization_name && <p>{me.organization_name}</p>}
        </section>
        <button type="button" className="dash-stat dash-stat--dates" onClick={() => document.getElementById("home-dates")?.scrollIntoView?.({ behavior: "smooth" })}>
          <span className="dash-stat-icon" aria-hidden="true">
            <IconCalendar size={24} />
          </span>
          <span className="dash-stat-num">{reminders?.length ?? "–"}</span>
          <span className="dash-stat-label">{reminders?.length === 1 ? "anstehender Termin" : "anstehende Termine"}</span>
        </button>
        <button type="button" className="dash-stat dash-stat--tasks" onClick={onOpenDrafts}>
          <span className="dash-stat-icon" aria-hidden="true">
            <IconHint size={24} />
          </span>
          <span className="dash-stat-num">{drafts?.length ?? "–"}</span>
          <span className="dash-stat-label">{drafts?.length === 1 ? "offener Entwurf" : "offene Entwürfe"}</span>
        </button>
        <button type="button" className="dash-stat dash-stat--clients" onClick={onOpenClients}>
          <span className="dash-stat-icon" aria-hidden="true">
            <IconClients size={24} />
          </span>
          <span className="dash-stat-num">{clients.length}</span>
          <span className="dash-stat-label">{clients.length === 1 ? "zugeordneter Klient" : "zugeordnete Klienten"}</span>
        </button>
        <button type="button" className="dash-stat dash-stat--birthdays" onClick={onOpenClients}>
          <span className="dash-stat-icon" aria-hidden="true">
            <IconCake size={24} />
          </span>
          <span className="dash-stat-num">{birthdays.length}</span>
          <span className="dash-stat-label">{birthdays.length === 1 ? "Geburtstag" : "Geburtstage"}</span>
        </button>
      </div>

      <Section id="home-new" title="Neue Dokumentation">
        <div className="quick-actions">
          <button type="button" className="tile-button tile--care" onClick={() => onNewDoc("care")}>
            <span className="tile-icon">
              <IconCare />
            </span>
            <span className="tile-text">
              <span className="tile-title">Betreuungs&shy;dokumentation</span>
              <span className="tile-sub">Verlauf für einen Klienten</span>
            </span>
          </button>
          <button type="button" className="tile-button tile--group" onClick={() => onNewDoc("group")}>
            <span className="tile-icon">
              <IconGroup />
            </span>
            <span className="tile-text">
              <span className="tile-title">Gruppen&shy;dokumentation</span>
              <span className="tile-sub">Mehrere Klienten gemeinsam</span>
            </span>
          </button>
          <button type="button" className="tile-button tile--measure" onClick={() => onNewDoc("measure")}>
            <span className="tile-icon">
              <IconMeasure />
            </span>
            <span className="tile-text">
              <span className="tile-title">Maßnahmen&shy;nachweis</span>
              <span className="tile-sub">Belehrung mit Teilnehmerliste</span>
            </span>
          </button>
          <button type="button" className="tile-button tile--clients" onClick={onOpenClients}>
            <span className="tile-icon">
              <IconClients />
            </span>
            <span className="tile-text">
              <span className="tile-title">Meine Klienten</span>
              <span className="tile-sub">Übersicht und Verlauf</span>
            </span>
          </button>
        </div>
        <form
          className="search-row dash-search"
          onSubmit={(e) => {
            e.preventDefault();
            onSearch(query);
          }}
        >
          <label htmlFor="home-q" className="sr-only">
            Dokumentationen durchsuchen
          </label>
          <input
            id="home-q"
            type="search"
            placeholder="Dokumentationen durchsuchen …"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="submit" className="primary">
            Suchen
          </button>
        </form>
      </Section>

      <div className="dash-cols">
        <Section id="home-dates" title="Termine">
          {reminders === null && <p role="status">Wird geladen …</p>}
          {reminders?.length === 0 && <p className="muted">Keine anstehenden Wiedervorlagen.</p>}
          <ul className="dash-list">
            {reminders?.slice(0, 8).map((r) => (
              <li key={`${r.kind}-${r.client_id}-${r.title}-${r.date}`}>
                <button type="button" className="dash-item" onClick={() => openClient(r.client_id)}>
                  <span className={`dash-day dash-day--${r.kind === "expired" || r.days < 0 ? "late" : r.days <= 1 ? "soon" : "later"}`}>
                    <span className="dash-day-num">{r.date.slice(8, 10)}</span>
                    <span className="dash-day-month">{formatDate(r.date).slice(3, 5)}.</span>
                  </span>
                  <span className="dash-item-text">
                    <strong>{r.title}</strong>
                    <span className="muted">
                      {r.client_name} · {r.kind === "review" ? "Wiedervorlage" : "Gültigkeit"} {dueLabel(r)}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
          {reminders && reminders.length > 8 && <p className="muted small-text">und {reminders.length - 8} weitere</p>}
          <p className="muted small-text">
            Angezeigt werden Wiedervorlagen und abgelaufene Dokumente der Klientenakten. Folgetermine aus
            Dokumentationen und frei planbare Termine folgen.
          </p>
        </Section>

        <Section
          id="home-drafts"
          title="Offene Entwürfe"
          actions={
            drafts && drafts.length > 0 ? (
              <button type="button" className="link" onClick={onOpenDrafts}>
                Alle anzeigen
              </button>
            ) : undefined
          }
        >
          {drafts === null && <p role="status">Wird geladen …</p>}
          {drafts?.length === 0 && <p className="muted">Keine offenen Entwürfe.</p>}
          <div className="doc-list" role="list">
            {drafts?.slice(0, 5).map((d) => (
              <div role="listitem" key={d.id}>
                <DocCard doc={d} onOpen={onOpenDoc} />
              </div>
            ))}
          </div>
        </Section>

        <Section id="home-recent" title="Letzte Ereignisse">
          {recent.length === 0 && <p className="muted">Noch keine abgeschlossenen Dokumentationen.</p>}
          <ul className="dash-list">
            {recent.map((d) => (
              <li key={d.id}>
                <button type="button" className="dash-item" onClick={() => onOpenDoc(d.id)}>
                  <span className="dash-day dash-day--later">
                    <span className="dash-day-num">{d.service_date.slice(8, 10)}</span>
                    <span className="dash-day-month">{formatDate(d.service_date).slice(3, 5)}.</span>
                  </span>
                  <span className="dash-item-text">
                    <strong>{d.participants.map((x) => x.name).join(", ") || d.group_name || "–"}</strong>
                    <span className="muted">
                      {DOC_TYPE_LABELS[d.doc_type]}
                      {d.author_name ? ` · ${d.author_name}` : ""}
                    </span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </Section>
      </div>

      <Section
        id="home-favs"
        title={favorites.length > 0 ? "Meine Favoriten" : "Meine Klienten"}
        actions={
          <button type="button" className="link" onClick={onOpenClients}>
            Alle anzeigen
          </button>
        }
      >
        {clients.length === 0 && <p className="muted">Ihnen sind derzeit keine Klienten zugeordnet.</p>}
        {clients.length > 0 && favorites.length === 0 && (
          <p className="muted small-text">
            Mit dem Stern unter „Meine Klienten“ legen Sie fest, wer hier erscheint.
          </p>
        )}
        <ul className="dash-clients">
          {(favorites.length > 0 ? favorites : clients).slice(0, 8).map((c) => (
            <li key={c.id}>
              <button type="button" className="dash-client" onClick={() => openClient(c.id)}>
                {c.photo_version ? (
                  <img className="client-photo" src={`/api/clients/${c.id}/photo?v=${encodeURIComponent(c.photo_version)}`} alt="" width={48} height={48} loading="lazy" />
                ) : (
                  <span className="client-photo client-photo--placeholder dash-client-initials" aria-hidden="true">
                    {(c.first_name[0] ?? "") + (c.last_name[0] ?? "")}
                  </span>
                )}
                <span className="dash-item-text">
                  <strong>
                    {c.first_name} {c.last_name}
                  </strong>
                  <span className="muted">
                    {c.favorite && <IconStar size={14} filled />} Nr. {c.customer_number}
                    {c.due_documents > 0 && ` · ${c.due_documents} fällig`}
                  </span>
                </span>
                <IconDocs size={18} />
              </button>
            </li>
          ))}
        </ul>
      </Section>

      <Section id="home-quick" title="Schnelldokumentation">
        <QuickNote
          userId={me.id}
          online={online}
          onSynced={reload}
          clients={clients.map((c) => ({
            id: c.id,
            name: `${c.last_name}, ${c.first_name}`,
            customer_number: c.customer_number,
          }))}
        />
      </Section>
    </div>
  );
}
