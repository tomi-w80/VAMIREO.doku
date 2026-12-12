import "fake-indexeddb/auto";
import { webcrypto } from "node:crypto";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { QuickNote } from "../components/QuickNote";
import {
  addNote,
  forgetProfile,
  listNotes,
  loadProfile,
  MAX_AGE_HOURS,
  rememberProfile,
  resetForTests,
  type OfflineClient,
} from "./store";
import { syncNotes } from "./sync";

// jsdom bringt kein crypto.subtle mit – die Web-Crypto-Umsetzung von Node ist dieselbe Schnittstelle
if (!globalThis.crypto?.subtle) vi.stubGlobal("crypto", webcrypto);

const CLIENTS: OfflineClient[] = [{ id: "k1", name: "Meyer, Monika", customer_number: "0815" }];
const PROFILE = { user_id: "u1", display_name: "Anna Beispiel", organization_name: "Musterorganisation gGmbH", clients: CLIENTS };
const note = (id: string, userId = "u1") => ({
  id, user_id: userId, client_id: "k1", client_name: "Meyer, Monika", content: "Geheime Notiz ohne Empfang", service_date: "2026-11-15",
});
const json = (b: unknown, status = 200) =>
  new Response(JSON.stringify(b), { status, headers: { "Content-Type": "application/json" } });

function rawRecords(): Promise<{ id: string; data: ArrayBuffer }[]> {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open("vamireo-offline");
    open.onsuccess = () => {
      const all = open.result.transaction("records").objectStore("records").getAll();
      all.onsuccess = () => {
        open.result.close();
        resolve(all.result);
      };
      all.onerror = () => reject(all.error);
    };
  });
}

function setOnline(value: boolean) {
  Object.defineProperty(navigator, "onLine", { value, configurable: true });
  window.dispatchEvent(new Event(value ? "online" : "offline"));
}

beforeEach(async () => {
  await resetForTests();
  setOnline(true);
  vi.spyOn(window, "confirm").mockReturnValue(true);
});
afterEach(() => vi.restoreAllMocks());

describe("Offline-Speicher", () => {
  it("legt Notizen und Klientenliste nur verschlüsselt ab", async () => {
    await rememberProfile(PROFILE);
    await addNote(note("n1"));
    const stored = await rawRecords();
    expect(stored.map((r) => r.id).sort()).toEqual(["note:n1", "profile"]);
    const bytes = stored.map((r) => new TextDecoder().decode(r.data)).join("");
    expect(bytes).not.toContain("Geheime Notiz");
    expect(bytes).not.toContain("Meyer");
    // … und liest sie wieder richtig
    expect((await listNotes("u1"))[0].content).toBe("Geheime Notiz ohne Empfang");
    expect((await loadProfile())?.clients).toEqual(CLIENTS);
  });

  it("zeigt Notizen nur dem Benutzer, der sie geschrieben hat", async () => {
    await addNote(note("n1", "u1"));
    await addNote(note("n2", "u2"));
    expect((await listNotes("u1")).map((n) => n.id)).toEqual(["n1"]);
    expect((await listNotes("u2")).map((n) => n.id)).toEqual(["n2"]);
  });

  it("löscht Profil und Klientenliste nach Ablauf der Frist und beim Abmelden – Notizen bleiben", async () => {
    await rememberProfile(PROFILE);
    await addNote(note("n1"));
    const now = Date.now();
    vi.spyOn(Date, "now").mockReturnValue(now + (MAX_AGE_HOURS + 1) * 3600 * 1000);
    expect(await loadProfile()).toBeNull();
    vi.restoreAllMocks();
    expect(await loadProfile()).toBeNull(); // wirklich gelöscht, nicht nur ausgeblendet
    await rememberProfile(PROFILE);
    await forgetProfile();
    expect(await loadProfile()).toBeNull();
    expect(await listNotes("u1")).toHaveLength(1);
  });
});

describe("Übertragung", () => {
  it("sendet jede Notiz mit ihrer Kennung und leert den Ausgang", async () => {
    await addNote(note("n1"));
    await addNote(note("n2"));
    const bodies: Record<string, unknown>[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (_input, init) => {
      bodies.push(JSON.parse(String(init?.body)));
      return json({ id: "d" }, 201);
    });
    expect(await syncNotes("u1")).toEqual({ sent: 2, rejected: 0, remaining: 0, stopped: null });
    expect(bodies.map((b) => b.client_ref)).toEqual(["n1", "n2"]);
    expect(bodies[0]).toMatchObject({ doc_type: "quick", service_date: "2026-11-15", participants: [{ client_id: "k1" }] });
    expect(await listNotes("u1")).toEqual([]);
  });

  it("behält Notizen bei fehlender Verbindung, abgelaufener Sitzung und Serverfehler", async () => {
    await addNote(note("n1"));
    const fetchMock = vi.spyOn(globalThis, "fetch");
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    expect((await syncNotes("u1")).stopped).toBe("offline");
    fetchMock.mockResolvedValueOnce(json({ detail: "Nicht angemeldet." }, 401));
    expect((await syncNotes("u1")).stopped).toBe("auth");
    fetchMock.mockResolvedValueOnce(json({ detail: "x" }, 503));
    expect((await syncNotes("u1")).stopped).toBe("server");
    expect(await listNotes("u1")).toHaveLength(1);
  });

  it("verwirft vom Server abgelehnte Notizen nicht, sondern zeigt den Grund", async () => {
    await addNote(note("n1"));
    vi.spyOn(globalThis, "fetch").mockResolvedValue(json({ detail: "Kein Zugriff auf diesen Klienten." }, 404));
    expect(await syncNotes("u1")).toEqual({ sent: 0, rejected: 1, remaining: 0, stopped: null });
    const [kept] = await listNotes("u1");
    expect(kept.state).toBe("rejected");
    expect(kept.error).toBe("Kein Zugriff auf diesen Klienten.");
    expect(kept.content).toBe("Geheime Notiz ohne Empfang");
  });
});

describe("Schnelldokumentation ohne Verbindung", () => {
  async function write(text: string) {
    fireEvent.change(screen.getByLabelText("Klient"), { target: { value: "k1" } });
    fireEvent.change(screen.getByLabelText("Kurznotiz"), { target: { value: text } });
  }

  it("speichert offline auf dem Gerät, ohne den Server zu rufen, und überträgt später", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async () => json({ id: "d" }, 201));
    const onSynced = vi.fn();
    const { rerender } = render(<QuickNote userId="u1" clients={CLIENTS} online={false} onSynced={onSynced} />);
    await write("Unterwegs notiert");
    fireEvent.click(screen.getByRole("button", { name: "Auf dem Gerät speichern" }));
    expect(await screen.findByText(/auf diesem Gerät gespeichert/)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
    expect(await screen.findByRole("heading", { name: "Noch nicht übertragen (1)" })).toBeInTheDocument();
    expect(screen.getByLabelText("Kurznotiz")).toHaveValue("");
    expect(screen.queryByRole("button", { name: /Diktieren/ })).toBeNull();
    expect(screen.getByRole("button", { name: "Jetzt übertragen" })).toBeDisabled();

    rerender(<QuickNote userId="u1" clients={CLIENTS} online onSynced={onSynced} />);
    fireEvent.click(screen.getByRole("button", { name: "Jetzt übertragen" }));
    await waitFor(() => expect(onSynced).toHaveBeenCalled());
    await waitFor(() => expect(screen.queryByRole("heading", { name: /Noch nicht übertragen/ })).toBeNull());
    expect(await listNotes("u1")).toEqual([]);
  });

  it("legt die Notiz in den Ausgang, wenn die Verbindung beim Speichern abreißt", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    render(<QuickNote userId="u1" clients={CLIENTS} online />);
    await write("Verbindung reißt ab");
    fireEvent.click(screen.getByRole("button", { name: "Als Entwurf speichern" }));
    expect(await screen.findByRole("heading", { name: "Noch nicht übertragen (1)" })).toBeInTheDocument();
    expect((await listNotes("u1"))[0].content).toBe("Verbindung reißt ab");
  });

  it("zeigt Fehler des Servers an und legt dann nichts in den Ausgang", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(json({ detail: "Kein Zugriff." }, 404));
    render(<QuickNote userId="u1" clients={CLIENTS} online />);
    await write("x");
    fireEvent.click(screen.getByRole("button", { name: "Als Entwurf speichern" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Kein Zugriff.");
    expect(await listNotes("u1")).toEqual([]);
    expect(screen.getByLabelText("Kurznotiz")).toHaveValue("x"); // Text bleibt stehen
  });
});

describe("Start ohne Verbindung", () => {
  it("zeigt die Offline-Ansicht nur, wenn das Gerät innerhalb der Frist angemeldet war", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    setOnline(false);
    const first = render(<App />);
    expect(await screen.findByRole("heading", { name: "Anmelden" })).toBeInTheDocument(); // nichts gemerkt
    first.unmount();

    await rememberProfile(PROFILE);
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Keine Verbindung zum Server" })).toBeInTheDocument();
    expect(screen.getByText(/Guten Tag, Anna Beispiel/)).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Meyer, Monika (0815)" })).toBeInTheDocument();
    expect(screen.queryByRole("navigation", { name: "Hauptnavigation" })).toBeNull(); // sonst nichts erreichbar
  });

  it("verlangt nach Rückkehr der Verbindung die Anmeldung, wenn die Sitzung abgelaufen ist", async () => {
    await rememberProfile(PROFILE);
    await addNote(note("n1"));
    const fetchMock = vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    setOnline(false);
    render(<App />);
    await screen.findByRole("heading", { name: "Keine Verbindung zum Server" });
    fetchMock.mockResolvedValue(json({ detail: "Nicht angemeldet." }, 401));
    setOnline(true);
    expect(await screen.findByRole("heading", { name: "Anmelden" })).toBeInTheDocument();
    expect(screen.getByText(/eine Notiz wartet auf die Übertragung/)).toBeInTheDocument();
    expect(await listNotes("u1")).toHaveLength(1); // nichts verloren
  });
});
