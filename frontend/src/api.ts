/**
 * Schlanker API-Client. Sicherheit wird im Backend geprüft – das Frontend zeigt nur an.
 * Ändernde Anfragen senden das CSRF-Token aus der Anmeldung im Header (AUTH-008).
 */

export type HealthState = "pruefe" | "ok" | "nicht-erreichbar";

export type Me = {
  id: string;
  username: string;
  display_name: string;
  roles: string[];
  /** Rechte aus „Rollen & Rechte“ – steuert nur die Anzeige; geprüft wird im Server. */
  permissions: string[];
  /** Auf diesem Server eingerichtete Zusatzfunktionen, z. B. "speech" (Spracherfassung). */
  features: string[];
  /** Name aus VAMIREO.sys → Organisation (Anzeige im Seitenkopf). */
  organization_name: string | null;
  /** Kennung des eigenen Profilbilds; null = kein Bild. */
  avatar_version: string | null;
  /** Von der Administration vergebenes Passwort: erst ändern, dann arbeiten (Nr. 39). */
  must_change_password: boolean;
  /** local | ldap – AD-Konten ändern ihr Passwort im Windows-Konto */
  auth_source?: string;
  /** ok | verify (Code eingeben) | setup (Pflicht bei Sys-Rechten: erst einrichten) – HL-401 */
  mfa?: "ok" | "verify" | "setup";
  mfa_enabled?: boolean;
  /** Sys-Rechte: Zwei-Faktor ist Pflicht und nicht abschaltbar (TA-P03) */
  mfa_required?: boolean;
  csrf_token: string;
};

export type GroupRef = { id: string; name: string };

/** Klient in der Übersicht „Meine Klienten“. */
export type ClientCard = {
  id: string;
  customer_number: string;
  first_name: string;
  last_name: string;
  birth_date: string | null;
  department: string | null;
  /** Kennung des Profilfotos für die Bildadresse; null = kein Foto. */
  photo_version: string | null;
  favorite: boolean;
  groups: GroupRef[];
  last_documentation: string | null;
  due_documents: number;
  open_drafts: number;
  /** Geburtstag in den nächsten 14 oder vergangenen 7 Tagen; days < 0 = liegt zurück. */
  birthday: { date: string; days: number; age: number } | null;
};
export type ClientOverview = { clients: ClientCard[]; groups: GroupRef[] };

export type ClientSummary = {
  id: string;
  customer_number: string;
  first_name: string;
  last_name: string;
  birth_date: string | null;
  department: string | null;
};

export type ClientDetail = ClientSummary & {
  birth_place: string | null;
  entry_date: string | null;
  salutation: string | null;
  street: string | null;
  house_number: string | null;
  postal_code: string | null;
  city: string | null;
  district: string | null;
  contract_start: string | null;
  personnel_number: string | null;
  has_photo: boolean;
  groups: string[];
  assigned_staff: string[];
};

export type AdminUser = {
  id: string;
  username: string;
  display_name: string;
  auth_source: string;
  is_active: boolean;
  roles: string[];
  last_login_at: string | null;
  email: string | null;
  must_change_password: boolean;
  /** Zwei-Faktor eingerichtet bzw. vorgeschrieben (Sys-Rechte, HL-401) */
  mfa_enabled?: boolean;
  mfa_required?: boolean;
  /** Hinweis bei Administrationsrolle am AD-Konto oder gemischten Rollen (HL-402) */
  role_warning?: string | null;
  /** AD-Konto nicht mehr in der VAMIREO-Gruppe seit (Sperre nach Frist) */
  directory_missing_since?: string | null;
  /** Nur nach Anlegen/Zurücksetzen: Ergebnis des E-Mail-Versands */
  mail_status?: string | null;
  mail_message?: string | null;
};

/** Status des E-Mail-Versands (ADR 0008) – nur Systemadministration. */
export type MailStatus = {
  enabled: boolean;
  /** "sys": in VAMIREO.doku gespeichert, "env": aus der Umgebung (.env) */
  source: "sys" | "env";
  version: string;
  /** Update-Mitteilung eingeschaltet (TA-M07) */
  version_notice: boolean;
  announced_version: string | null;
  recipients: number;
  without_address: number;
  own_address: boolean;
};

export type Group = {
  id: string;
  name: string;
  department_id: string;
  department: string;
  is_active: boolean;
};

export type AdminClient = {
  id: string;
  customer_number: string;
  first_name: string;
  last_name: string;
  birth_date: string | null;
  department: string | null;
  is_active: boolean;
  has_photo: boolean;
  version: number;
};

export type AdminClientDetail = AdminClient & {
  birth_place: string | null;
  entry_date: string | null;
  salutation: string | null;
  street: string | null;
  house_number: string | null;
  postal_code: string | null;
  city: string | null;
  district: string | null;
  contract_start: string | null;
  personnel_number: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
  groups: { membership_id: string; group_id: string; name: string }[];
  staff: { assignment_id: string; user_id: string; display_name: string }[];
};

export type HistoryEntry = {
  id: string;
  changed_at: string;
  changed_by_name: string | null;
  source: string;
  reason: string | null;
  import_job_id: string | null;
  changes: Record<string, [unknown, unknown]>;
};

export type ImportCounts = Record<string, number>;

export type ImportRow = {
  line: number;
  customer_number: string | null;
  status: "new" | "changed" | "unchanged" | "error";
  data: Record<string, string | null> | null;
  changes: Record<string, [string | null, string | null]> | null;
  changed_fields: string[];
  errors: string[];
  warnings: string[];
};

export type ImportJob = {
  id: string;
  created_at: string;
  created_by_name: string | null;
  file_sha256: string;
  size_bytes: number;
  encoding: string;
  delimiter: string;
  date_format: string;
  clear_empty: boolean;
  status: "preview" | "executed" | "discarded" | "expired";
  strategy: string | null;
  preview_counts: ImportCounts;
  result_counts: ImportCounts | null;
  executed_at: string | null;
  purged_at: string | null;
};

export type ImportJobDetail = ImportJob & {
  column_mapping: Record<string, string>;
  file_errors: string[];
  file_warnings: string[];
  rows: ImportRow[];
};

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    /** Strukturierte Zusatzangaben des Servers (z. B. mögliche Dubletten). */
    public detail?: unknown,
  ) {
    super(message);
  }
}

let csrfToken: string | null = null;

export function setCsrfToken(token: string | null) {
  csrfToken = token;
}

/** Wird aufgerufen, wenn die Sitzung abgelaufen ist (401). */
let onUnauthorized: () => void = () => {};
export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler;
}

function errorMessage(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown })?.detail;
  if (typeof detail === "string") return detail;
  if (detail && typeof detail === "object" && "message" in detail) {
    return String((detail as { message: unknown }).message);
  }
  if (Array.isArray(detail)) {
    // Validierungsfehler von FastAPI – erste Meldung anzeigen
    const first = detail[0] as { msg?: string };
    return (first?.msg ?? "Ungültige Eingabe.").replace(/^Value error, /, "");
  }
  if (status >= 500) return "Serverfehler. Bitte später erneut versuchen.";
  return `Anfrage fehlgeschlagen (${status}).`;
}

export async function api<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    form?: FormData;
    skipAuthRedirect?: boolean;
  } = {},
): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  // Bei FormData setzt der Browser Content-Type inkl. Boundary selbst.
  if (method !== "GET" && csrfToken) headers["X-CSRF-Token"] = csrfToken;

  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      credentials: "same-origin",
      body: options.form ?? (options.body !== undefined ? JSON.stringify(options.body) : undefined),
    });
  } catch {
    throw new ApiError(0, "Server nicht erreichbar. Bitte Verbindung prüfen.");
  }

  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && !options.skipAuthRedirect) onUnauthorized();
    throw new ApiError(
      response.status,
      errorMessage(response.status, body),
      (body as { detail?: unknown } | null)?.detail,
    );
  }
  return body as T;
}

/** POST mit Formulardaten, Antwort als Datei (z. B. Probedruck als PDF). */
export async function apiBlob(path: string, form: FormData): Promise<Blob> {
  const headers: Record<string, string> = {};
  if (csrfToken) headers["X-CSRF-Token"] = csrfToken;
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: "POST",
      headers,
      credentials: "same-origin",
      body: form,
    });
  } catch {
    throw new ApiError(0, "Server nicht erreichbar. Bitte Verbindung prüfen.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    if (response.status === 401) onUnauthorized();
    throw new ApiError(
      response.status,
      errorMessage(response.status, body),
      (body as { detail?: unknown } | null)?.detail,
    );
  }
  return response.blob();
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthState> {
  try {
    const response = await fetch("/api/health/ready", { signal, credentials: "same-origin" });
    return response.ok ? "ok" : "nicht-erreichbar";
  } catch {
    return "nicht-erreichbar";
  }
}

export const ROLE_LABELS: Record<string, string> = {
  system_admin: "Systemadministration",
  org_admin: "Organisationsadministration",
  directory_admin: "Verzeichnis-Administration (AD)",
  lead: "Leitung",
  staff: "Betreuungskraft",
  auditor: "Prüfung/Revision",
};

/** Wer den Bereich doku sieht (Nr. 40) – die Systemadministration nicht. */
export const DOKU_ROLES = ["staff", "lead", "org_admin", "auditor"];
export const hasDoku = (me: Me) => me.roles.some((r) => DOKU_ROLES.includes(r));
/** Administrationsrollen – nur lokale Konten, getrennt von fachlichen Rollen (HL-402) */
export const SYS_ROLES = ["system_admin", "directory_admin"];

export const FIELD_LABELS: Record<string, string> = {
  customer_number: "Kundennummer",
  first_name: "Vorname",
  last_name: "Nachname",
  birth_date: "Geburtsdatum",
  birth_place: "Geburtsort",
  entry_date: "Eintrittsdatum",
  salutation: "Anrede",
  street: "Straße",
  house_number: "Hausnummer",
  postal_code: "PLZ",
  city: "Ort",
  district: "Ortsteil",
  contract_start: "Vertragsbeginn",
  personnel_number: "Personalnummer",
  department: "Fachbereich",
  is_active: "Aktivstatus",
  photo: "Profilfoto",
};

const dateTimeFormat = new Intl.DateTimeFormat("de-DE", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "Europe/Berlin",
});

/** Zeitpunkte werden in UTC gespeichert und in Europe/Berlin angezeigt (DB-002). */
export function formatDateTime(value: string | null): string {
  return value ? dateTimeFormat.format(new Date(value)) : "–";
}

/** Anzeige eines Feldwerts aus Verlauf/Import (Datum ISO → TT.MM.JJJJ). */
export function formatValue(value: unknown): string {
  if (value === null || value === undefined || value === "") return "(leer)";
  if (typeof value === "boolean") return value ? "aktiv" : "archiviert";
  if (typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)) return formatDate(value);
  return String(value);
}

export function formatDate(value: string | null): string {
  if (!value) return "–";
  const [y, m, d] = value.slice(0, 10).split("-");
  return `${d}.${m}.${y}`;
}

// ------------------------------------------------------------------ Dokumentation (P3)

export type DocType = "care" | "group" | "measure" | "quick";
export type DocStatus = "draft" | "final" | "corrected";

export const DOC_TYPE_LABELS: Record<DocType, string> = {
  care: "Betreuungsdokumentation",
  group: "Gruppendokumentation",
  measure: "Maßnahmennachweis",
  quick: "Schnelldokumentation",
};

export const DOC_STATUS_LABELS: Record<DocStatus, string> = {
  draft: "Entwurf",
  final: "Abgeschlossen",
  corrected: "Korrigiert",
};

export const ATTENDANCE_LABELS: Record<string, string> = {
  present: "anwesend",
  absent: "abwesend",
  excused: "entschuldigt",
};

export const ACK_LABELS: Record<string, string> = {
  not_required: "–",
  pending: "Quittierung ausstehend",
  acknowledged: "quittiert",
  refused: "verweigert",
};

export const ACK_SUMMARY_LABELS: Record<string, string> = {
  pending: "Quittierung ausstehend",
  partial: "Quittierung teilweise",
  complete: "Quittierung vollständig",
};

export type Category = { id: string; name: string; is_active: boolean };
export type MyGroup = { id: string; name: string; department: string };

export type DocParticipant = {
  client_id: string;
  customer_number: string;
  name: string;
  attendance: string | null;
  ack_status: string;
};

export type DocSummary = {
  id: string;
  doc_type: DocType;
  status: DocStatus;
  service_date: string;
  start_time: string | null;
  end_time: string | null;
  title: string | null;
  excerpt: string;
  category_name: string | null;
  group_name: string | null;
  author_name: string | null;
  is_own: boolean;
  created_at: string;
  finalized_at: string | null;
  version_no: number;
  backdated_days: number;
  participants: DocParticipant[];
  hidden_participants: number;
  ack: string | null;
  addenda_count: number;
  has_follow_up: boolean;
  attachment_count: number;
};

export type DocAttachment = {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  scan_status: "clean" | "not_scanned";
  uploaded_at: string;
  uploaded_by_name: string | null;
  after_final: boolean;
};

export type Colleague = { id: string; display_name: string };

/** Felder der Betreuungsdokumentation (Eingliederungshilfe) mit Leitfrage. */
export const CARE_FIELDS = [
  { key: "goal", label: "Betreuungsziel / Förderziel", hint: "Bezug zum individuellen Teilhabeziel" },
  { key: "action_taken", label: "Durchgeführte Maßnahme", hint: "Was wurde konkret getan?" },
  { key: "outcome", label: "Ergebnis / Reaktion", hint: "Wie hat der Klient reagiert?" },
  { key: "follow_up", label: "Weiterer Handlungsbedarf", hint: "Ist etwas zu veranlassen?" },
] as const;
export type CareFieldKey = (typeof CARE_FIELDS)[number]["key"];

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

export type DocVersionMeta = {
  version_no: number;
  created_at: string;
  created_by_name: string | null;
  kind: "final" | "correction";
  reason: string | null;
  content_hash: string;
};

export type DocDetail = DocSummary & {
  content: string;
  responsible: string | null;
  materials: string | null;
  goal: string | null;
  action_taken: string | null;
  outcome: string | null;
  follow_up: string | null;
  involved_persons: string | null;
  involved_staff: { user_id: string; name: string }[];
  attachments: DocAttachment[];
  category_id: string | null;
  group_id: string | null;
  lock_version: number;
  versions: DocVersionMeta[];
  addenda: { id: string; created_at: string; author_name: string | null; text: string }[];
  permissions: {
    can_edit: boolean;
    can_correct: boolean;
    can_addendum: boolean;
    can_sign: boolean;
    signed: boolean;
  };
  signatures: DocSignature[];
};

export type DocSignature = {
  id: string;
  signer_kind: "client" | "employee";
  signer_name: string;
  client_id: string | null;
  signer_user_id: string | null;
  version_no: number;
  content_hash: string;
  current: boolean;
  captured_at: string;
  captured_by_name: string | null;
  pointer_type: string;
};

export type DocVersionDetail = DocVersionMeta & {
  snapshot: {
    content: string;
    title: string | null;
    service_date: string;
    category: { name: string } | null;
    participants: { customer_number: string; name: string; attendance: string | null }[];
  };
  hidden_participants: number;
};

/** Heutiges Datum in Europe/Berlin als JJJJ-MM-TT (für Datumsfelder). */
export function todayIso(): string {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "Europe/Berlin" }).format(new Date());
}

export function formatTimeRange(start: string | null, end: string | null): string {
  if (!start && !end) return "";
  return `${start?.slice(0, 5) ?? "?"}–${end?.slice(0, 5) ?? "?"} Uhr`;
}

// ------------------------------------------------------------------ Kontakte (Klientenakte)

export type RoleRef = { id: string; name: string };
export type ContactRoleItem = RoleRef & { is_active: boolean; person_count: number };

export type ContactPerson = {
  id: string;
  kind: "person" | "organization";
  display_name: string;
  title: string | null;
  first_name: string | null;
  last_name: string | null;
  organization: string | null;
  street: string | null;
  postal_code: string | null;
  city: string | null;
  phone: string | null;
  mobile: string | null;
  email: string | null;
  notes: string | null;
  whatsapp_ok: boolean;
  is_active: boolean;
  roles: RoleRef[];
  client_count: number;
};

export type ContactPersonBrief = {
  id: string;
  display_name: string;
  organization: string | null;
  city: string | null;
  roles: RoleRef[];
};

export type ClientContact = {
  id: string;
  person_id: string;
  person: ContactPerson;
  role: RoleRef;
  valid_from: string;
  valid_until: string | null;
  status: "active" | "future" | "ended";
  is_emergency: boolean;
  note: string | null;
};

// ------------------------------------------------------------------ Klientenakte

export type CatalogItem = { id: string; name: string; is_active: boolean; key: string | null; usage: number };

export type ClientDocumentItem = {
  id: string;
  doc_type: CatalogItem;
  title: string;
  description: string | null;
  document_date: string | null;
  valid_until: string | null;
  review_on: string | null;
  filename: string;
  content_type: string;
  size_bytes: number;
  scan_status: "clean" | "not_scanned";
  uploaded_at: string;
  uploaded_by_name: string | null;
  status: "active" | "archived";
  archived_at: string | null;
  archive_reason: string | null;
  expired: boolean;
  review_due: boolean;
};

export type ClientNoteItem = {
  id: string;
  text: string;
  valid_until: string | null;
  created_at: string;
  created_by_name: string | null;
  status: "active" | "archived";
  expired: boolean;
};

export type ConsentState = "granted" | "refused" | "revoked" | "expired" | "missing";

export type ConsentItem = {
  id: string;
  purpose: CatalogItem;
  decision: "granted" | "refused";
  state: ConsentState;
  declared_on: string;
  given_by: string;
  valid_until: string | null;
  note: string | null;
  document_id: string | null;
  created_at: string;
  created_by_name: string | null;
  revoked_on: string | null;
  revoke_note: string | null;
};

export type ConsentOverview = {
  summary: { purpose: CatalogItem; state: ConsentState; current: ConsentItem | null }[];
  history: ConsentItem[];
};

export const CONSENT_STATE_LABELS: Record<ConsentState, string> = {
  granted: "erteilt",
  refused: "verweigert",
  revoked: "widerrufen",
  expired: "abgelaufen",
  missing: "nicht erfasst",
};

/** Hat der Benutzer mindestens eines der Rechte? (nur Anzeige, AUTH-001) */
export const can = (me: Me, ...keys: string[]) => keys.some((k) => me.permissions.includes(k));

// ---------------------------------------------------------------- Mitteilungen (ADR 0006)

export type PurposeRef = { id: string; name: string; key: string | null };

export type ClientPhoneItem = {
  id: string;
  number: string;
  label: string | null;
  whatsapp_ok: boolean;
  note: string | null;
  status: string;
  purposes: PurposeRef[];
};

export type MessageTemplateItem = {
  id: string;
  name: string;
  purpose: PurposeRef;
  whatsapp_name: string;
  language: string;
  body: string;
  param_count: number;
  is_active: boolean;
};

export type MessageTarget =
  | { kind: "client"; client_id: string }
  | { kind: "group"; group_id: string };

export type MessageRecipientPreview = {
  key: string;
  client_id: string;
  client_name: string;
  name: string;
  relation: string;
  number: string;
};

export type MessagePreview = {
  target_label: string;
  clients: number;
  recipients: MessageRecipientPreview[];
  without: string[];
};

export type MessageStatus = "queued" | "sent" | "delivered" | "read" | "failed";

export type MessageBatchItem = {
  id: string;
  created_at: string;
  purpose: string;
  template_name: string;
  body: string;
  target_label: string;
  total: number;
  counts: Record<MessageStatus, number>;
  recipients: { client_name: string; name: string; number: string; status: MessageStatus; error_code: string | null }[];
};

export const MESSAGE_STATUS_LABELS: Record<MessageStatus, string> = {
  queued: "wartet",
  sent: "gesendet",
  delivered: "zugestellt",
  read: "gelesen",
  failed: "fehlgeschlagen",
};

/** Verständlicher Text zu einem Fehlercode des Versands (ohne Inhalte). */
export function messageErrorLabel(code: string | null): string {
  if (!code) return "";
  if (code === "meta_131026") return "Nummer ist über WhatsApp nicht erreichbar";
  if (code === "meta_131047") return "Empfänger hat länger nicht geantwortet (Vorlage nötig)";
  if (code === "meta_132001") return "Vorlage ist bei Meta nicht freigegeben oder unbekannt";
  if (code === "meta_132000") return "Anzahl der Angaben passt nicht zur Vorlage bei Meta";
  if (code === "unreachable") return "WhatsApp war nicht erreichbar";
  if (code.startsWith("http_401") || code === "meta_190") return "Zugangsdaten für WhatsApp sind ungültig";
  return `Fehler ${code.replace(/^meta_/, "")}`;
}

/** Anschrift in einer Zeile: „Musterweg 12, 06484 Quedlinburg (Ortsteil)“ – oder null. */
export function formatAddress(c: {
  street: string | null;
  house_number: string | null;
  postal_code: string | null;
  city: string | null;
  district: string | null;
}): string | null {
  const line1 = [c.street, c.house_number].filter(Boolean).join(" ");
  const line2 = [c.postal_code, c.city].filter(Boolean).join(" ");
  const text = [line1, line2].filter(Boolean).join(", ");
  if (!text) return c.district || null;
  return c.district ? `${text} (${c.district})` : text;
}

/** Nach bewusstem Abmelden keine automatische Windows-Anmeldung (TA-SSO25). */
export const NO_AUTO_WINDOWS_LOGIN = "vamireo-doku.no-auto-windows-login";

export function rememberNoAutoWindowsLogin(on: boolean) {
  try {
    if (on) sessionStorage.setItem(NO_AUTO_WINDOWS_LOGIN, "1");
    else sessionStorage.removeItem(NO_AUTO_WINDOWS_LOGIN);
  } catch {
    // ohne Sitzungsspeicher (z. B. privates Fenster) einfach weiter
  }
}

export function noAutoWindowsLogin(): boolean {
  try {
    return sessionStorage.getItem(NO_AUTO_WINDOWS_LOGIN) === "1";
  } catch {
    return false;
  }
}

export type WindowsLoginAvailability = { available: boolean; auto_login: boolean };

/**
 * Windows-Anmeldung (HL-403): Der Server antwortet zuerst mit 401 „Negotiate“; ein Browser auf
 * einem Domänenrechner sendet daraufhin selbst das Kerberos-Ticket. Der Kopf X-VAMIREO-Login
 * zeigt dem Server, dass die Anfrage von dieser Seite kommt (TA-SSO26).
 */
export async function windowsLogin(): Promise<Me> {
  let response: Response;
  try {
    response = await fetch("/api/auth/kerberos", {
      method: "POST",
      headers: { Accept: "application/json", "X-VAMIREO-Login": "1" },
      credentials: "same-origin",
    });
  } catch {
    throw new ApiError(0, "Server nicht erreichbar. Bitte Verbindung prüfen.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const message =
      response.status === 401 && (body as { code?: string } | null)?.code === "negotiate"
        ? "Dieser Rechner hat keine Windows-Anmeldung mitgeschickt. Bitte mit Benutzername und Passwort anmelden."
        : errorMessage(response.status, body);
    throw new ApiError(response.status, message);
  }
  return body as Me;
}
