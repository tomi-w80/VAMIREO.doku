import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, ApiError, formatDateTime, todayIso, type DocDetail } from "../api";
import {
  addNote,
  listNotes,
  newNoteId,
  offlineSupported,
  OUTBOX_EVENT,
  removeNote,
  type OfflineClient,
  type OfflineNote,
} from "../offline/store";
import { syncNotes, type SyncResult } from "../offline/sync";
import { appendDictation, Dictate } from "./Dictate";

type Props = {
  userId: string;
  clients: OfflineClient[];
  online: boolean;
  /** Nach einer Speicherung auf dem Server (direkt oder aus dem Ausgang) */
  onSynced?: () => void;
};

/**
 * Schnelldokumentation, die auch ohne Verbindung funktioniert (ADR 0007): Ist der Server
 * nicht erreichbar, wandert die Notiz in den „Ausgang“ auf dem Gerät und wird übertragen,
 * sobald wieder Verbindung besteht.
 */
export function QuickNote({ userId, clients, online, onSynced }: Props) {
  const [clientId, setClientId] = useState("");
  const [content, setContent] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: "ok" | "error" | "queued"; text: string } | null>(null);

  const queue = async () => {
    const client = clients.find((c) => c.id === clientId);
    if (!client || !offlineSupported()) {
      setMessage({ kind: "error", text: "Keine Verbindung zum Server. Bitte später erneut versuchen." });
      return false;
    }
    await addNote({
      id: newNoteId(),
      user_id: userId,
      client_id: client.id,
      client_name: client.name,
      content: content.trim(),
      service_date: todayIso(),
    });
    setMessage({
      kind: "queued",
      text: "Keine Verbindung – die Notiz ist auf diesem Gerät gespeichert und wird automatisch übertragen, sobald wieder Verbindung besteht.",
    });
    return true;
  };

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      let stored = false;
      if (!online) stored = await queue();
      else {
        try {
          await api<DocDetail>("/documentations", {
            method: "POST",
            body: {
              doc_type: "quick",
              service_date: todayIso(),
              content,
              participants: [{ client_id: clientId }],
            },
          });
          stored = true;
          setMessage({
            kind: "ok",
            text: "Schnelldokumentation als Entwurf gespeichert – Sie finden sie unter „Offene Entwürfe“.",
          });
          onSynced?.();
        } catch (err) {
          // Verbindung genau jetzt abgerissen: nicht verlieren, sondern in den Ausgang legen
          if (err instanceof ApiError && err.status === 0) stored = await queue();
          else setMessage({ kind: "error", text: err instanceof ApiError ? err.message : "Fehler." });
        }
      }
      if (stored) setContent("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <form className="form-grid" onSubmit={save}>
        <label htmlFor="q-client">Klient</label>
        <select id="q-client" value={clientId} onChange={(e) => setClientId(e.target.value)} required>
          <option value="">– bitte wählen –</option>
          {clients.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name} ({c.customer_number})
            </option>
          ))}
        </select>
        <label htmlFor="q-text">Kurznotiz</label>
        <textarea
          id="q-text"
          rows={3}
          maxLength={20000}
          value={content}
          onChange={(e) => setContent(e.target.value)}
          required
        />
        {/* Diktieren braucht den Server – ohne Verbindung ausgeblendet */}
        {online && <Dictate field="Kurznotiz" onText={(t) => setContent((c) => appendDictation(c, t))} />}
        <button type="submit" className="primary" disabled={busy}>
          {online ? "Als Entwurf speichern" : "Auf dem Gerät speichern"}
        </button>
      </form>
      {message && (
        <p
          className={message.kind === "ok" ? "success" : message.kind === "queued" ? "warning" : "error"}
          role={message.kind === "error" ? "alert" : "status"}
        >
          {message.text}
        </p>
      )}
      <Outbox userId={userId} online={online} onSynced={onSynced} />
    </>
  );
}

function syncMessage(r: SyncResult): string {
  const parts: string[] = [];
  if (r.sent > 0) parts.push(r.sent === 1 ? "1 Notiz übertragen" : `${r.sent} Notizen übertragen`);
  if (r.rejected > 0) parts.push(`${r.rejected} vom Server abgelehnt`);
  if (r.stopped === "offline") parts.push("keine Verbindung zum Server");
  if (r.stopped === "auth") parts.push("bitte neu anmelden, dann wird übertragen");
  if (r.stopped === "server") parts.push("Server meldet einen Fehler – später erneut");
  return parts.join(" · ") || "Nichts zu übertragen.";
}

/** Noch nicht übertragene Kurznotizen dieses Benutzers auf diesem Gerät. */
export function Outbox({ userId, online, onSynced }: { userId: string; online: boolean; onSynced?: () => void }) {
  const [notes, setNotes] = useState<OfflineNote[]>([]);
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState<string | null>(null);

  const reload = useCallback(() => {
    listNotes(userId)
      .then(setNotes)
      .catch(() => setNotes([]));
  }, [userId]);
  useEffect(() => {
    reload();
    window.addEventListener(OUTBOX_EVENT, reload);
    return () => window.removeEventListener(OUTBOX_EVENT, reload);
  }, [reload]);

  if (notes.length === 0) return null;
  const pending = notes.filter((n) => n.state === "pending").length;

  const transfer = async () => {
    setBusy(true);
    try {
      const result = await syncNotes(userId);
      setInfo(syncMessage(result));
      if (result.sent > 0) onSynced?.();
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="outbox" aria-labelledby="outbox-title">
      <div className="row-between">
        <h3 id="outbox-title">Noch nicht übertragen ({notes.length})</h3>
        {pending > 0 && (
          <button type="button" className="small" disabled={busy || !online} onClick={() => void transfer()}>
            {busy ? "Wird übertragen …" : "Jetzt übertragen"}
          </button>
        )}
      </div>
      <p className="muted small-text">
        Diese Notizen liegen verschlüsselt nur auf diesem Gerät. Sie werden automatisch übertragen,
        sobald Verbindung besteht und Sie angemeldet sind.
      </p>
      <ul className="plain outbox-list">
        {notes.map((n) => (
          <li key={n.id} className={n.state === "rejected" ? "outbox-item outbox-item--rejected" : "outbox-item"}>
            <div>
              <strong>{n.client_name}</strong>{" "}
              <span className="muted small-text">· geschrieben {formatDateTime(n.created_at)}</span>
              <div className="pre">{n.content}</div>
              {n.state === "rejected" && (
                <div className="small-text outbox-error">
                  Vom Server abgelehnt: {n.error} Bitte den Text bei Bedarf neu erfassen und diesen
                  Eintrag danach löschen.
                </div>
              )}
            </div>
            <button
              type="button"
              className="small"
              aria-label={`Nicht übertragene Notiz zu ${n.client_name} löschen`}
              onClick={() =>
                window.confirm("Diese Notiz endgültig löschen? Sie wurde noch nicht übertragen.") &&
                void removeNote(n.id)
              }
            >
              Löschen
            </button>
          </li>
        ))}
      </ul>
      {info && (
        <p className="muted" role="status">
          {info}
        </p>
      )}
    </section>
  );
}
