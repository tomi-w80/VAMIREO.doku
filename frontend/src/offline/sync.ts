import { api, ApiError } from "../api";
import { listNotes, rejectNote, removeNote, type OfflineNote } from "./store";

export type SyncResult = {
  sent: number;
  rejected: number;
  remaining: number;
  /** Warum die Übertragung endete, wenn noch Notizen offen sind */
  stopped: "offline" | "auth" | "server" | null;
};

let running: Promise<SyncResult> | null = null;

/**
 * Überträgt die offline geschriebenen Kurznotizen als Entwürfe (ADR 0007).
 * Jede Notiz trägt ihre Kennung als `client_ref` – der Server legt sie auch bei
 * wiederholten Versuchen nur einmal an.
 */
export function syncNotes(userId: string): Promise<SyncResult> {
  running ??= run(userId).finally(() => {
    running = null;
  });
  return running;
}

async function run(userId: string): Promise<SyncResult> {
  const pending = (await listNotes(userId)).filter((n) => n.state === "pending");
  const result: SyncResult = { sent: 0, rejected: 0, remaining: pending.length, stopped: null };
  for (const note of pending) {
    try {
      await send(note);
      await removeNote(note.id);
      result.sent += 1;
      result.remaining -= 1;
    } catch (e) {
      const status = e instanceof ApiError ? e.status : 0;
      if (status === 0) return { ...result, stopped: "offline" };
      if (status === 401 || status === 403) return { ...result, stopped: "auth" };
      if (status >= 500) return { ...result, stopped: "server" };
      // Der Server lehnt genau diese Notiz ab (z. B. kein Zugriff mehr auf den Klienten):
      // nicht verwerfen, sondern zur Ansicht behalten.
      await rejectNote(note, e instanceof ApiError ? e.message : "Die Notiz wurde abgelehnt.");
      result.rejected += 1;
      result.remaining -= 1;
    }
  }
  return result;
}

function send(note: OfflineNote): Promise<unknown> {
  return api("/documentations", {
    method: "POST",
    skipAuthRedirect: true, // eine abgelaufene Sitzung darf den Ausgang nicht leeren
    body: {
      doc_type: "quick",
      service_date: note.service_date,
      content: note.content,
      participants: [{ client_id: note.client_id }],
      client_ref: note.id,
    },
  });
}
