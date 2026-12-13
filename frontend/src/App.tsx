import { useCallback, useEffect, useRef, useState } from "react";
import {
  api,
  ApiError,
  can,
  DOKU_ROLES,
  hasDoku,
  rememberNoAutoWindowsLogin,
  setCsrfToken,
  setUnauthorizedHandler,
  SYS_ROLES,
  type DocType,
  type Me,
} from "./api";
import { forgetProfile, listNotes, loadProfile, type OfflineProfile } from "./offline/store";
import { syncNotes } from "./offline/sync";
import { useOnline } from "./offline/useOnline";
import { OfflineView } from "./components/OfflineView";
import { ACCESS, Admin, type AdminTab } from "./components/Admin";
import { ClientView } from "./components/ClientView";
import { DocEditor, type EditorMode } from "./components/docs/DocEditor";
import { DocList, type DocFilters } from "./components/docs/DocList";
import { DocView } from "./components/docs/DocView";
import { FirstPassword } from "./components/FirstPassword";
import { Home } from "./components/Home";
import { Login } from "./components/Login";
import { MyClients, rememberClient } from "./components/MyClients";
import { BrandHeader } from "./components/Brand";
import { Sidebar, type NavItem } from "./components/Sidebar";
import { Changelog, SoftwareInfo } from "./components/SoftwareInfo";
import { HandbookPage } from "./help/HandbookPage";
import { HelpLink } from "./help/HelpLink";
import type { BookKey } from "./help/docs";
import { MfaSetupPage, MfaVerifyPage } from "./components/Mfa";
import { HeaderTools } from "./components/Header";
import { ProfileView } from "./components/Profile";
import { Messages } from "./components/Messages";
import { SpeechContext, speechSupported } from "./components/Dictate";
import {
  IconAudit,
  IconBuilding,
  IconCatalog,
  IconClients,
  IconContacts,
  IconDocs,
  IconGear,
  IconGroup,
  IconHome,
  IconInfo,
  IconLink,
  IconMessage,
  IconNewDoc,
  IconUsers,
} from "./components/Icons";

export type View =
  | { name: "home" }
  | { name: "clients" }
  | { name: "client"; id: string }
  | { name: "docs"; filters?: DocFilters }
  | { name: "doc"; id: string }
  | { name: "editor"; mode: EditorMode; back: View }
  | { name: "admin"; tab: AdminTab }
  | { name: "info" }
  | { name: "changelog" }
  | { name: "handbook"; book: BookKey; section?: string }
  | { name: "profile" }
  | { name: "messages"; clientId?: string };

/** Seiten mit breiten Tabellen nutzen die volle Breite (bis 1500 px) statt 1000 px. */
const WIDE_ADMIN: AdminTab[] = ["users", "directory", "org", "clients", "contact-persons", "permissions", "audit"];
function isWide(view: View): boolean {
  if (view.name === "clients" || view.name === "home") return true;
  if (view.name === "admin") return WIDE_ADMIN.includes(view.tab);
  return false;
}

/** Hauptnavigation (exportiert für Tests der Menüstruktur). */
export const NAV: NavItem[] = [
  {
    id: "doku",
    label: "VAMIREO.doku",
    short: "doku",
    icon: IconDocs,
    roles: DOKU_ROLES,
    children: [
      { id: "home", label: "Übersicht", icon: IconHome },
      { id: "clients", label: "Meine Klienten", icon: IconClients },
      { id: "docs", label: "Dokumentationen", icon: IconDocs },
      { id: "new", label: "Neue Dokumentation", icon: IconNewDoc },
      { id: "messages", label: "Mitteilungen", icon: IconMessage, perms: ["messages.send"] },
      // Fachliche Verwaltung (Organisationsadministration) bleibt bei der Anwendung (HL-404)
      {
        id: "grp-clients",
        label: "Klienten & Gruppen",
        icon: IconGroup,
        children: [
          { id: "admin:clients", label: "Klienten", ...ACCESS["clients"] },
          { id: "admin:import", label: "CSV-Import", ...ACCESS["import"] },
          { id: "admin:org", label: "Gruppen & Zuordnungen", ...ACCESS["org"] },
        ],
      },
      {
        id: "grp-contacts",
        label: "Kontakte",
        icon: IconContacts,
        children: [
          { id: "admin:contact-persons", label: "Kontaktpersonen", ...ACCESS["contact-persons"] },
          { id: "admin:contact-roles", label: "Kontaktrollen", ...ACCESS["contact-roles"] },
        ],
      },
      {
        id: "grp-catalogs",
        label: "Kataloge",
        icon: IconCatalog,
        children: [
          { id: "admin:client-doc-types", label: "Dokumentarten", ...ACCESS["client-doc-types"] },
          { id: "admin:consent-purposes", label: "Einwilligungszwecke", ...ACCESS["consent-purposes"] },
          { id: "admin:phone-purposes", label: "Rufnummernzwecke", ...ACCESS["phone-purposes"] },
          { id: "admin:message-templates", label: "Nachrichtenvorlagen", ...ACCESS["message-templates"] },
          { id: "admin:categories", label: "Doku-Kategorien", ...ACCESS["categories"] },
          { id: "admin:departments", label: "Fachbereiche", ...ACCESS["departments"] },
        ],
      },
    ],
  },
  {
    // Pflichtgliederung des Sys-Bereichs (TA §5.1, HL-404) – Reihenfolge und Bezeichnungen fest
    id: "sys",
    label: "sys",
    short: "sys",
    icon: IconGear,
    children: [
      {
        id: "grp-users",
        label: "Benutzer und Rechte",
        icon: IconUsers,
        children: [
          { id: "admin:users", label: "Benutzer", ...ACCESS["users"] },
          { id: "admin:permissions", label: "Rollen und Rechte", ...ACCESS["permissions"] },
        ],
      },
      {
        id: "grp-organization",
        label: "Organisation",
        icon: IconBuilding,
        children: [{ id: "admin:organization", label: "Organisation", ...ACCESS["organization"] }],
      },
      {
        id: "grp-connections",
        label: "Anbindungen",
        icon: IconLink,
        children: [
          { id: "admin:directory", label: "Verzeichnisdienst (LDAP)", ...ACCESS["directory"] },
          { id: "admin:mail", label: "E-Mail-Versand", ...ACCESS["mail"] },
        ],
      },
      {
        id: "grp-system",
        label: "System",
        icon: IconAudit,
        children: [
          { id: "admin:settings", label: "Einstellungen", ...ACCESS["settings"] },
          { id: "admin:audit", label: "Audit-Protokoll", ...ACCESS["audit"] },
        ],
      },
      {
        // Für alle Angemeldeten sichtbar (TA-S01)
        id: "grp-info",
        label: "Info",
        icon: IconInfo,
        children: [
          { id: "info", label: "Software-Info" },
          { id: "changelog", label: "Changelog" },
          { id: "handbook", label: "Benutzerhandbuch" },
          // Nur mit Sys-Rechten (TA-H09)
          { id: "admin-handbook", label: "Administrationshandbuch", roles: SYS_ROLES },
        ],
      },
    ],
  },
];

/** Start nach der Anmeldung: Übersicht mit fachlicher Rolle, sonst die Benutzerverwaltung. */
function startView(me: Me): View {
  if (hasDoku(me)) return { name: "home" };
  if (me.roles.includes("system_admin")) return { name: "admin", tab: "users" };
  if (me.roles.includes("directory_admin")) return { name: "admin", tab: "directory" };
  return { name: "info" };
}

function navId(view: View): string {
  switch (view.name) {
    case "admin":
      return `admin:${view.tab}`;
    case "client":
    case "clients":
      return "clients";
    case "docs":
    case "doc":
      return "docs";
    case "editor":
      return view.mode.kind === "new" ? "new" : "docs";
    case "info":
      return "info";
    case "changelog":
      return "changelog";
    case "handbook":
      return view.book === "admin" ? "admin-handbook" : "handbook";
    case "profile":
      return ""; // eigener Knopf im Seitenkopf
    case "messages":
      return "messages";
    default:
      return "home";
  }
}

export default function App({ initialView }: { initialView?: View } = {}) {
  // undefined = wird geladen, null = nicht angemeldet
  const [me, setMe] = useState<Me | null | undefined>(undefined);
  const [view, setView] = useState<View>({ name: "home" });
  const [menuOpen, setMenuOpen] = useState(false);
  // Seitenleiste eingeklappt (nur Symbole) – je Gerät gemerkt
  const [navCollapsed, setNavCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem("vamireo.nav.collapsed") === "1";
    } catch {
      return false;
    }
  });
  const toggleNavCollapsed = useCallback(() => {
    setNavCollapsed((value) => {
      try {
        window.localStorage.setItem("vamireo.nav.collapsed", value ? "0" : "1");
      } catch {
        // Speicher nicht verfügbar – gilt dann nur bis zum Neuladen.
      }
      return !value;
    });
  }, []);
  const [notice, setNotice] = useState<string | null>(null);
  const [offline, setOffline] = useState<OfflineProfile | null>(null);
  const online = useOnline();

  const applyMe = useCallback((value: Me | null) => {
    setCsrfToken(value?.csrf_token ?? null);
    setMe(value);
  }, []);

  // Neu angemeldet: auf der Übersicht starten
  const startFor = me ? `${me.id}|${me.roles.join(",")}` : "";
  // Aufruf über eine feste Adresse (z. B. /handbuch/administration#…): nach der Anmeldung dorthin
  const pending = useRef(initialView);
  useEffect(() => {
    if (!startFor || !me) return;
    const target = pending.current;
    pending.current = undefined;
    setView(target ?? startView(me));
  }, [startFor]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    setUnauthorizedHandler(() => {
      applyMe(null);
      setNotice("Ihre Sitzung ist abgelaufen. Bitte melden Sie sich erneut an.");
    });
    api<Me>("/auth/me", { skipAuthRedirect: true })
      .then(applyMe)
      .catch(async (e) => {
        // Server nicht erreichbar (kein Empfang): eingeschränkte Offline-Ansicht, falls dieses
        // Gerät innerhalb der Frist schon angemeldet war (ADR 0007)
        if (e instanceof ApiError && e.status === 0) setOffline(await loadProfile().catch(() => null));
        applyMe(null);
      });
  }, [applyMe]);

  /** Aus der Offline-Ansicht zurück: Sitzung prüfen; ist sie abgelaufen, neu anmelden. */
  const reconnect = useCallback(async () => {
    try {
      applyMe(await api<Me>("/auth/me", { skipAuthRedirect: true }));
      setOffline(null);
    } catch (e) {
      if (e instanceof ApiError && e.status === 0) return; // weiterhin keine Verbindung
      const waiting = offline ? (await listNotes(offline.user_id).catch(() => [])).length : 0;
      setOffline(null);
      setNotice(
        waiting > 0
          ? `Bitte melden Sie sich an – ${waiting === 1 ? "eine Notiz wartet" : `${waiting} Notizen warten`} auf die Übertragung.`
          : "Bitte melden Sie sich erneut an.",
      );
    }
  }, [applyMe, offline]);

  useEffect(() => {
    if (online && offline && !me) void reconnect();
  }, [online, offline, me, reconnect]);

  // Angemeldet und verbunden: offline geschriebene Notizen im Hintergrund übertragen
  // Erst nach eigener Passwortvergabe: vorher sperrt der Server alle anderen Aufrufe (Nr. 39)
  const userId = me && !me.must_change_password ? me.id : undefined;
  useEffect(() => {
    if (!userId || !online) return;
    const run = () => void syncNotes(userId).catch(() => {});
    run();
    const timer = window.setInterval(run, 60_000);
    return () => window.clearInterval(timer);
  }, [userId, online]);

  const go = (next: View) => {
    setView(next);
    setMenuOpen(false);
    window.scrollTo(0, 0);
    document.getElementById("main")?.focus();
  };

  const logout = async () => {
    const waiting = me ? (await listNotes(me.id).catch(() => [])).filter((n) => n.state === "pending").length : 0;
    if (
      waiting > 0 &&
      !window.confirm(
        `${waiting === 1 ? "Eine Notiz ist" : `${waiting} Notizen sind`} noch nicht übertragen. ` +
          "Sie bleiben auf diesem Gerät gespeichert und werden nach Ihrer nächsten Anmeldung übertragen. Trotzdem abmelden?",
      )
    )
      return;
    await forgetProfile().catch(() => {}); // Klientenliste nicht auf dem Gerät zurücklassen
    // Nach bewusstem Abmelden nicht gleich wieder per Windows anmelden (TA-SSO25)
    rememberNoAutoWindowsLogin(true);
    try {
      await api("/auth/logout", { method: "POST" });
    } finally {
      applyMe(null);
      setView({ name: "home" });
      setNotice("Sie wurden abgemeldet.");
    }
  };

  const navigate = (id: string) => {
    if (id.startsWith("admin:")) return go({ name: "admin", tab: id.slice(6) as AdminTab });
    if (id === "clients") return go({ name: "clients" });
    if (id === "docs") return go({ name: "docs" });
    if (id === "new") return go({ name: "editor", mode: { kind: "new" }, back: view });
    if (id === "info") return go({ name: "info" });
    if (id === "changelog") return go({ name: "changelog" });
    if (id === "handbook") return go({ name: "handbook", book: "user" });
    if (id === "admin-handbook") return go({ name: "handbook", book: "admin" });
    if (id === "messages") return go({ name: "messages" });
    if (me) go(startView(me));
  };

  const refreshMe = () => {
    api<Me>("/auth/me")
      .then(applyMe)
      .catch(() => {});
  };

  const newDoc = (docType?: DocType, clientId?: string) =>
    go({ name: "editor", mode: { kind: "new", docType, clientId }, back: view });

  if (me === undefined) {
    return (
      <main className="app-main">
        <p role="status">Wird geladen …</p>
      </main>
    );
  }

  if (me === null) {
    if (offline) return <OfflineView profile={offline} online={online} onRetry={() => void reconnect()} />;
    return (
      <Login
        notice={notice}
        onLoggedIn={(value) => {
          setNotice(null);
          applyMe(value);
        }}
      />
    );
  }

  const current: View = view;

  // Reihenfolge wie im Server: zweiter Faktor, eigenes Passwort, Pflicht-Einrichtung (HL-401)
  if (me.mfa === "verify") {
    return <MfaVerifyPage me={me} onDone={refreshMe} onLogout={() => void logout()} />;
  }
  if (me.must_change_password) {
    return <FirstPassword me={me} onChanged={refreshMe} onLogout={() => void logout()} />;
  }
  if (me.mfa === "setup") {
    return <MfaSetupPage me={me} onDone={refreshMe} onLogout={() => void logout()} />;
  }

  // Neues AD-Konto ohne Rollen (Nr. 46): verständlicher Hinweis statt leerer Seiten
  if (me.roles.length === 0) {
    return (
      <>
        <BrandHeader center={me.organization_name} />
        <main className="app-main narrow" id="main">
          <section className="card no-roles" aria-labelledby="no-roles-title">
            <h2 id="no-roles-title">Noch keine Berechtigungen</h2>
            <p>
              Hallo {me.display_name}, Ihre Anmeldung hat geklappt. Für Ihr Konto sind in VAMIREO.doku aber noch keine Rollen vergeben.
            </p>
            <p>Bitte wenden Sie sich an die Administration. Sobald Rollen vergeben sind, melden Sie sich einfach erneut an.</p>
            <button type="button" className="primary" onClick={() => void logout()}>
              Abmelden
            </button>
          </section>
        </main>
      </>
    );
  }

  return (
    <>
      <a className="skip-link" href="#main">
        Zum Inhalt springen
      </a>
      <BrandHeader center={me.organization_name}>
        <HeaderTools
          me={me}
          refreshKey={`${current.name}`}
          profileActive={current.name === "profile"}
          onOpenProfile={() => go({ name: "profile" })}
          onOpenDrafts={() => go({ name: "docs", filters: { status: "draft", author: "me" } })}
          onOpenClient={(id) => {
            rememberClient(me.id, id);
            go({ name: "client", id });
          }}
        />
        {!online && (
          <span className="offline-badge" role="status" title="Keine Verbindung – Schnelldokumentation wird auf dem Gerät gespeichert">
            Offline
          </span>
        )}
        <button
          type="button"
          className="menu-toggle"
          aria-expanded={menuOpen}
          aria-controls="sidebar"
          onClick={() => setMenuOpen((o) => !o)}
        >
          {menuOpen ? "Menü schließen" : "Menü"}
        </button>
      </BrandHeader>
      <SpeechContext.Provider
        value={me.features.includes("speech") && can(me, "speech.use") && speechSupported()}
      >
      <div className={`layout${navCollapsed ? " layout--collapsed" : ""}`}>
        <Sidebar
          me={me}
          items={NAV}
          active={navId(current)}
          open={menuOpen}
          collapsed={navCollapsed}
          onToggleCollapsed={toggleNavCollapsed}
          onNavigate={navigate}
          onLogout={logout}
        />
        <main
          id="main"
          className={`app-main${isWide(current) ? " wide" : ""}`}
          tabIndex={-1}
        >
          <HelpLink
            page={current.name === "admin" ? `admin:${current.tab}` : current.name}
            canAdmin={me.roles.some((r) => SYS_ROLES.includes(r))}
            onOpen={(book, section) => go({ name: "handbook", book, section })}
          />
          {current.name === "home" && (
            <Home
              me={me}
              onOpenDoc={(id) => go({ name: "doc", id })}
              onNewDoc={(t) => newDoc(t)}
              onSearch={(q) => go({ name: "docs", filters: { q } })}
              onOpenClients={() => go({ name: "clients" })}
              onOpenClient={(id) => go({ name: "client", id })}
              onOpenDrafts={() => go({ name: "docs", filters: { status: "draft", author: "me" } })}
            />
          )}
          {current.name === "clients" && (
            <MyClients
              userId={me.id}
              onOpen={(id) => go({ name: "client", id })}
              onNewDoc={(clientId) => newDoc(undefined, clientId)}
            />
          )}
          {current.name === "client" && (
            <ClientView
              me={me}
              id={current.id}
              onBack={() => go({ name: "clients" })}
              onOpenDoc={(id) => go({ name: "doc", id })}
              onNewDoc={(clientId) => newDoc("care", clientId)}
              onMessage={(clientId) => go({ name: "messages", clientId })}
            />
          )}
          {current.name === "docs" && (
            <DocList
              key={JSON.stringify(current.filters ?? {})}
              initial={current.filters}
              onOpen={(id) => go({ name: "doc", id })}
            />
          )}
          {current.name === "doc" && (
            <DocView
              key={current.id}
              id={current.id}
              meId={me.id}
              meName={me.display_name}
              onBack={() => go({ name: "docs" })}
              onEdit={(doc) => go({ name: "editor", mode: { kind: "edit", doc }, back: view })}
              onCorrect={(doc) => go({ name: "editor", mode: { kind: "correct", doc }, back: view })}
              onDeleted={() => go({ name: "home" })}
            />
          )}
          {current.name === "editor" && (
            <DocEditor
              key={current.mode.kind === "new" ? "new" : `${current.mode.kind}-${current.mode.doc.id}`}
              mode={current.mode}
              onSaved={(doc) => go({ name: "doc", id: doc.id })}
              onCancel={() => go(current.back)}
            />
          )}
          {current.name === "admin" && (
            <Admin
              me={me}
              tab={current.tab}
              onMeChanged={refreshMe}
            />
          )}
          {current.name === "info" && <SoftwareInfo />}
          {current.name === "changelog" && <Changelog />}
          {current.name === "handbook" && (
            <HandbookPage
              book={current.book}
              section={current.section}
              canAdmin={me.roles.some((r) => SYS_ROLES.includes(r))}
              onOpenBook={(book, section) => go({ name: "handbook", book, section })}
            />
          )}
          {current.name === "profile" && (
            <ProfileView me={me} onChanged={refreshMe} onNavigate={navigate} />
          )}
          {current.name === "messages" && (
            <Messages
              key={current.clientId ?? "all"}
              enabled={me.features.includes("whatsapp")}
              initialClientId={current.clientId}
            />
          )}
        </main>
      </div>
      </SpeechContext.Provider>
    </>
  );
}
