import type { BookKey } from "./docs";

/** Hilfe im Kontext (TA-H07): Seite → Abschnitt im Handbuch. Ein Test prüft jedes Ziel. */
export type HelpTarget = { book: BookKey; id: string };

export const PAGE_HELP: Record<string, HelpTarget> = {
  home: { book: "user", id: "6-uebersicht" },
  clients: { book: "user", id: "7-meine-klienten" },
  client: { book: "user", id: "8-die-klientenakte" },
  docs: { book: "user", id: "11-dokumentationen-finden" },
  doc: { book: "user", id: "10-nach-dem-abschliessen" },
  editor: { book: "user", id: "9-dokumentation-erstellen" },
  messages: { book: "user", id: "12-mitteilungen" },
  profile: { book: "user", id: "4-mein-profil" },
  info: { book: "user", id: "15-handbuch-info-und-changelog" },
  changelog: { book: "user", id: "15-handbuch-info-und-changelog" },
  "admin:clients": { book: "user", id: "13-klienten-und-gruppen" },
  "admin:import": { book: "user", id: "13-klienten-und-gruppen" },
  "admin:org": { book: "user", id: "13-klienten-und-gruppen" },
  "admin:contact-persons": { book: "user", id: "14-kontakte-und-kataloge" },
  "admin:contact-roles": { book: "user", id: "14-kontakte-und-kataloge" },
  "admin:departments": { book: "user", id: "14-kontakte-und-kataloge" },
  "admin:categories": { book: "user", id: "14-kontakte-und-kataloge" },
  "admin:client-doc-types": { book: "user", id: "14-kontakte-und-kataloge" },
  "admin:consent-purposes": { book: "user", id: "14-kontakte-und-kataloge" },
  "admin:phone-purposes": { book: "user", id: "14-kontakte-und-kataloge" },
  "admin:message-templates": { book: "user", id: "14-kontakte-und-kataloge" },
  "admin:users": { book: "admin", id: "a1-benutzer-und-rechte" },
  "admin:permissions": { book: "admin", id: "rollen-und-rechte" },
  "admin:organization": { book: "admin", id: "a2-organisation" },
  "admin:directory": { book: "admin", id: "a3-verzeichnisdienst-ldap" },
  "admin:mail": { book: "admin", id: "a4-e-mail-versand" },
  "admin:settings": { book: "admin", id: "a5-einstellungen" },
  "admin:audit": { book: "admin", id: "a6-audit-protokoll" },
};
