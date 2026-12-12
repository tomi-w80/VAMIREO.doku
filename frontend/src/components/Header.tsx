import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Me } from "../api";
import { IconBell, IconGear } from "./Icons";

export type NotificationItem = { label: string; client_id: string };
export type Notification = {
  key: string;
  severity: "info" | "warning";
  title: string;
  text: string;
  count: number;
  target: "drafts" | "clients";
  items: NotificationItem[];
};
type Notifications = { total: number; notifications: Notification[] };

const REFRESH_MS = 5 * 60 * 1000;

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  const letters = parts.length > 1 ? parts[0][0] + parts[parts.length - 1][0] : (parts[0] ?? "?").slice(0, 2);
  return letters.toUpperCase();
}

/** Eigenes Profilbild oder – ohne Bild – die Initialen. */
export function Avatar({ me, size = 36 }: { me: Pick<Me, "display_name" | "avatar_version">; size?: number }) {
  const style = { width: size, height: size, fontSize: Math.round(size * 0.4) };
  return me.avatar_version ? (
    <img
      className="avatar"
      style={style}
      src={`/api/me/avatar?v=${encodeURIComponent(me.avatar_version)}`}
      alt=""
      width={size}
      height={size}
    />
  ) : (
    <span className="avatar avatar--initials" style={style} aria-hidden="true">
      {initials(me.display_name)}
    </span>
  );
}

/**
 * Glocke mit Benachrichtigungen. Die Hinweise werden vom Server bei jedem Abruf frisch
 * berechnet (z. B. offene Entwürfe, fällige Wiedervorlagen) – nichts wird gespeichert.
 */
export function NotificationsBell({
  refreshKey,
  onOpenDrafts,
  onOpenClient,
}: {
  /** Ändert sich bei jedem Seitenwechsel – dann wird neu geladen. */
  refreshKey: string;
  onOpenDrafts: () => void;
  onOpenClient: (id: string) => void;
}) {
  const [data, setData] = useState<Notifications>({ total: 0, notifications: [] });
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);

  const load = useCallback(() => {
    api<Notifications>("/me/notifications").then(setData).catch(() => {});
  }, []);
  useEffect(() => {
    load();
    const timer = window.setInterval(load, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [load, refreshKey]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    const onClick = (e: MouseEvent) => {
      if (root.current && !root.current.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onClick);
    };
  }, [open]);

  const label =
    data.total === 0
      ? "Benachrichtigungen: keine"
      : `Benachrichtigungen: ${data.total} ${data.total === 1 ? "Hinweis" : "Hinweise"}`;

  return (
    <div className="bell" ref={root}>
      <button
        type="button"
        className="header-icon"
        aria-label={label}
        aria-expanded={open}
        aria-controls="bell-panel"
        title="Benachrichtigungen"
        onClick={() => {
          if (!open) load();
          setOpen(!open);
        }}
      >
        <IconBell size={22} />
        {data.total > 0 && (
          <span className="bell-badge" aria-hidden="true">
            {data.total > 99 ? "99+" : data.total}
          </span>
        )}
      </button>
      {open && (
        <div id="bell-panel" className="bell-panel" role="region" aria-label="Benachrichtigungen">
          <h2>Benachrichtigungen</h2>
          {data.notifications.length === 0 && <p className="muted">Keine Hinweise – alles erledigt.</p>}
          <ul>
            {data.notifications.map((n) => (
              <li key={n.key} className={`bell-item bell-item--${n.severity}`}>
                <strong>{n.title}</strong>
                <p>{n.text}</p>
                {n.target === "drafts" && (
                  <button
                    type="button"
                    className="link"
                    onClick={() => {
                      setOpen(false);
                      onOpenDrafts();
                    }}
                  >
                    Meine Entwürfe anzeigen
                  </button>
                )}
                {n.items.length > 0 && (
                  <ul className="bell-links">
                    {n.items.map((i) => (
                      <li key={i.client_id}>
                        <button
                          type="button"
                          className="link"
                          onClick={() => {
                            setOpen(false);
                            onOpenClient(i.client_id);
                          }}
                        >
                          {i.label}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

/** Rechter Teil des Seitenkopfs: Glocke, Zahnrad (Mein Profil), angemeldeter Benutzer. */
export function HeaderTools({
  me,
  refreshKey,
  profileActive,
  onOpenProfile,
  onOpenDrafts,
  onOpenClient,
}: {
  me: Me;
  refreshKey: string;
  profileActive: boolean;
  onOpenProfile: () => void;
  onOpenDrafts: () => void;
  onOpenClient: (id: string) => void;
}) {
  return (
    <>
      <NotificationsBell refreshKey={refreshKey} onOpenDrafts={onOpenDrafts} onOpenClient={onOpenClient} />
      <button
        type="button"
        className="header-icon"
        aria-label="Mein Profil und Einstellungen"
        aria-current={profileActive ? "page" : undefined}
        title="Mein Profil und Einstellungen"
        onClick={onOpenProfile}
      >
        <IconGear size={22} />
      </button>
      <span className="header-user" title={`Angemeldet als ${me.display_name} (${me.username})`}>
        <Avatar me={me} />
        <span className="header-user-name">
          <span className="sr-only">Angemeldet als </span>
          {me.display_name}
        </span>
      </span>
    </>
  );
}
