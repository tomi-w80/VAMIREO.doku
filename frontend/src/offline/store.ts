/**
 * Offline-Speicher für die Schnelldokumentation (ADR 0007).
 *
 * Auf dem Gerät liegt so wenig wie möglich und nur verschlüsselt:
 *  - wer zuletzt angemeldet war (Name) und die Liste der eigenen Klienten (Name, Kundennummer),
 *    damit ohne Verbindung ein Klient gewählt werden kann – höchstens MAX_AGE_HOURS alt;
 *  - noch nicht übertragene Kurznotizen (der „Ausgang“).
 * Verschlüsselt wird mit AES-GCM; der Schlüssel ist nicht auslesbar („non-extractable“) und
 * liegt in der Browser-Datenbank dieses Geräts. Das schützt vor dem Auslesen der gespeicherten
 * Dateien, ersetzt aber nicht die Gerätesperre.
 */

const DB_NAME = "vamireo-offline";
const KEY_STORE = "keys";
const RECORD_STORE = "records";
const PROFILE_ID = "profile";

/** So lange darf ohne erneuten Kontakt zum Server offline gearbeitet werden. */
export const MAX_AGE_HOURS = 12;

export type OfflineClient = { id: string; name: string; customer_number: string };
export type OfflineProfile = {
  user_id: string;
  display_name: string;
  organization_name: string | null;
  clients: OfflineClient[];
  saved_at: number;
};
export type OfflineNote = {
  /** zugleich die Kennung für den Server (client_ref) – schützt vor doppelter Übertragung */
  id: string;
  user_id: string;
  client_id: string;
  client_name: string;
  content: string;
  service_date: string;
  created_at: string;
  state: "pending" | "rejected";
  error?: string;
};

type Sealed = { id: string; user_id: string; kind: "profile" | "note"; iv: Uint8Array; data: ArrayBuffer };

export function offlineSupported(): boolean {
  return typeof indexedDB !== "undefined" && typeof crypto !== "undefined" && !!crypto.subtle;
}

function request<T>(req: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

let opening: Promise<IDBDatabase> | null = null;
function database(): Promise<IDBDatabase> {
  opening ??= new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, 1);
    req.onupgradeneeded = () => {
      req.result.createObjectStore(KEY_STORE);
      req.result.createObjectStore(RECORD_STORE, { keyPath: "id" });
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
  return opening;
}

/** Nur für Tests: Verbindung schließen, damit die Datenbank neu angelegt werden kann. */
export async function resetForTests(): Promise<void> {
  if (opening) (await opening).close();
  opening = null;
  await request(indexedDB.deleteDatabase(DB_NAME));
}

async function key(): Promise<CryptoKey> {
  const db = await database();
  const existing = await request<CryptoKey | undefined>(
    db.transaction(KEY_STORE).objectStore(KEY_STORE).get("main"),
  );
  if (existing) return existing;
  // nicht auslesbar: der Schlüssel kann benutzt, aber nicht exportiert werden
  const fresh = await crypto.subtle.generateKey({ name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
  await request(db.transaction(KEY_STORE, "readwrite").objectStore(KEY_STORE).put(fresh, "main"));
  return fresh;
}

async function seal(id: string, userId: string, kind: Sealed["kind"], value: unknown): Promise<void> {
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const data = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv },
    await key(),
    new TextEncoder().encode(JSON.stringify(value)),
  );
  const record: Sealed = { id, user_id: userId, kind, iv, data };
  const db = await database();
  await request(db.transaction(RECORD_STORE, "readwrite").objectStore(RECORD_STORE).put(record));
}

async function open<T>(record: Sealed): Promise<T | null> {
  try {
    const plain = await crypto.subtle.decrypt({ name: "AES-GCM", iv: record.iv }, await key(), record.data);
    return JSON.parse(new TextDecoder().decode(plain)) as T;
  } catch {
    return null; // nicht entschlüsselbar (z. B. Schlüssel verloren) – wie nicht vorhanden behandeln
  }
}

async function remove(id: string): Promise<void> {
  const db = await database();
  await request(db.transaction(RECORD_STORE, "readwrite").objectStore(RECORD_STORE).delete(id));
}

async function all(): Promise<Sealed[]> {
  const db = await database();
  return request<Sealed[]>(db.transaction(RECORD_STORE).objectStore(RECORD_STORE).getAll());
}

// ------------------------------------------------------------------ Profil und Klientenliste

/** Nach erfolgreichem Kontakt zum Server: merken, wer angemeldet ist und wen er dokumentieren darf. */
export async function rememberProfile(profile: Omit<OfflineProfile, "saved_at">): Promise<void> {
  if (!offlineSupported()) return;
  await seal(PROFILE_ID, profile.user_id, "profile", { ...profile, saved_at: Date.now() });
}

/** Liefert das gemerkte Profil – oder nichts, wenn es zu alt ist (dann wird es gelöscht). */
export async function loadProfile(): Promise<OfflineProfile | null> {
  if (!offlineSupported()) return null;
  const db = await database();
  const record = await request<Sealed | undefined>(
    db.transaction(RECORD_STORE).objectStore(RECORD_STORE).get(PROFILE_ID),
  );
  if (!record) return null;
  const profile = await open<OfflineProfile>(record);
  if (!profile || Date.now() - profile.saved_at > MAX_AGE_HOURS * 3600 * 1000) {
    await remove(PROFILE_ID);
    return null;
  }
  return profile;
}

/** Beim Abmelden: Profil und Klientenliste löschen. Nicht übertragene Notizen bleiben erhalten. */
export async function forgetProfile(): Promise<void> {
  if (!offlineSupported()) return;
  await remove(PROFILE_ID);
}

// --------------------------------------------------------------------------------- Ausgang

export function newNoteId(): string {
  return crypto.randomUUID();
}

export async function addNote(note: Omit<OfflineNote, "state" | "created_at">): Promise<OfflineNote> {
  const full: OfflineNote = { ...note, state: "pending", created_at: new Date().toISOString() };
  await seal(`note:${note.id}`, note.user_id, "note", full);
  notifyOutboxChanged();
  return full;
}

/** Nur die Notizen dieses Benutzers – andere Personen am selben Gerät sehen sie nicht. */
export async function listNotes(userId: string): Promise<OfflineNote[]> {
  if (!offlineSupported()) return [];
  const records = (await all()).filter((r) => r.kind === "note" && r.user_id === userId);
  const notes = await Promise.all(records.map((r) => open<OfflineNote>(r)));
  return notes
    .filter((n): n is OfflineNote => n !== null)
    .sort((a, b) => a.created_at.localeCompare(b.created_at));
}

export async function removeNote(id: string): Promise<void> {
  await remove(`note:${id}`);
  notifyOutboxChanged();
}

export async function rejectNote(note: OfflineNote, error: string): Promise<void> {
  await seal(`note:${note.id}`, note.user_id, "note", { ...note, state: "rejected", error });
  notifyOutboxChanged();
}

export const OUTBOX_EVENT = "vamireo:outbox";
function notifyOutboxChanged(): void {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(OUTBOX_EVENT));
}
