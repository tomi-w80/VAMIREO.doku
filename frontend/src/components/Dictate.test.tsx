import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { appendDictation, Dictate, SpeechContext } from "./Dictate";

/** Nachgebauter MediaRecorder: liefert beim Stoppen einen kleinen Tonschnipsel. */
class FakeRecorder {
  static isTypeSupported = (m: string) => m === "audio/webm;codecs=opus";
  state = "inactive";
  mimeType: string;
  ondataavailable: ((e: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;
  constructor(_stream: unknown, options?: { mimeType?: string }) {
    this.mimeType = options?.mimeType ?? "";
  }
  start() {
    this.state = "recording";
  }
  stop() {
    this.state = "inactive";
    this.ondataavailable?.({ data: new Blob(["ton"], { type: this.mimeType }) });
    this.onstop?.();
  }
}

const stopTrack = vi.fn();
let getUserMedia: ReturnType<typeof vi.fn>;

beforeEach(() => {
  stopTrack.mockClear();
  getUserMedia = vi.fn(async () => ({ getTracks: () => [{ stop: stopTrack }] }));
  vi.stubGlobal("MediaRecorder", FakeRecorder);
  Object.defineProperty(navigator, "mediaDevices", { value: { getUserMedia }, configurable: true });
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function renderDictate(onText = vi.fn(), enabled = true) {
  render(
    <SpeechContext.Provider value={enabled}>
      <Dictate field="Kurznotiz" onText={onText} />
    </SpeechContext.Provider>,
  );
  return onText;
}

describe("Spracherfassung", () => {
  it("nimmt auf, sendet nur an den eigenen Server und fügt den Text ein", async () => {
    const calls: { url: string; body: FormData }[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      calls.push({ url: String(input), body: init?.body as FormData });
      return new Response(JSON.stringify({ text: "Frau Meyer war konzentriert.", duration_s: 3 }), {
        headers: { "Content-Type": "application/json" },
      });
    });
    const onText = renderDictate();
    fireEvent.click(screen.getByRole("button", { name: "Diktieren: Kurznotiz" }));
    const stop = await screen.findByRole("button", { name: "Aufnahme stoppen: Kurznotiz" });
    expect(stop).toHaveAttribute("aria-pressed", "true");
    await act(async () => {
      fireEvent.click(stop);
    });
    await waitFor(() => expect(onText).toHaveBeenCalledWith("Frau Meyer war konzentriert."));
    expect(calls).toHaveLength(1);
    expect(calls[0].url).toBe("/api/speech/transcribe");
    expect((calls[0].body.get("audio") as File).name).toBe("aufnahme.webm");
    expect(stopTrack).toHaveBeenCalled(); // Mikrofon wieder freigegeben
  });

  it("meldet ein gesperrtes Mikrofon verständlich", async () => {
    getUserMedia.mockRejectedValueOnce(new Error("NotAllowedError"));
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    renderDictate();
    fireEvent.click(screen.getByRole("button", { name: "Diktieren: Kurznotiz" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Mikrofon ist nicht freigegeben");
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("zeigt Serverfehler an und fügt nichts ein", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Die Spracherkennung ist derzeit nicht erreichbar." }), {
        status: 503,
        headers: { "Content-Type": "application/json" },
      }),
    );
    const onText = renderDictate();
    fireEvent.click(screen.getByRole("button", { name: "Diktieren: Kurznotiz" }));
    const stop = await screen.findByRole("button", { name: "Aufnahme stoppen: Kurznotiz" });
    await act(async () => {
      fireEvent.click(stop);
    });
    expect(await screen.findByRole("alert")).toHaveTextContent("nicht erreichbar");
    expect(onText).not.toHaveBeenCalled();
  });

  it("erscheint nicht, wenn die Funktion nicht freigeschaltet ist", () => {
    renderDictate(vi.fn(), false);
    expect(screen.queryByRole("button", { name: /Diktieren/ })).toBeNull();
  });

  it("hängt Diktiertes mit Leerzeichen an und beachtet die Höchstlänge", () => {
    expect(appendDictation("", " Hallo. ")).toBe("Hallo.");
    expect(appendDictation("Erster Satz. ", "Zweiter Satz.")).toBe("Erster Satz. Zweiter Satz.");
    expect(appendDictation("abc", "defgh", 6)).toBe("abc de");
    expect(appendDictation("abc", "   ")).toBe("abc");
  });
});
