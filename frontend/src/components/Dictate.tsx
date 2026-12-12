import { createContext, useContext, useEffect, useRef, useState } from "react";
import { api, ApiError } from "../api";
import { IconMic } from "./Icons";

/**
 * Spracherfassung (Sprache zu Text) – Entscheidung Nr. 27, ADR 0005.
 * Die Aufnahme geht ausschließlich an den eigenen VAMIREO-Server (Whisper) und wird dort
 * nicht gespeichert. Es wird KEINE Spracherkennung des Browsers verwendet, weil diese die
 * Aufnahme an externe Anbieter senden würde.
 */
export const SpeechContext = createContext(false);

/** Höchstdauer je Aufnahme; danach wird automatisch gestoppt und erkannt. */
export const MAX_SECONDS = 120;

const MIME_CANDIDATES = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];

export function speechSupported(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.MediaRecorder !== "undefined" &&
    !!navigator.mediaDevices?.getUserMedia
  );
}

function pickMime(): string | undefined {
  return MIME_CANDIDATES.find((m) => window.MediaRecorder.isTypeSupported?.(m));
}

function extension(mime: string): string {
  if (mime.includes("mp4")) return "m4a";
  if (mime.includes("ogg")) return "ogg";
  return "webm";
}

/** Erkannten Text an vorhandenen Text anhängen (mit Leerzeichen, begrenzt auf maxLength). */
export function appendDictation(current: string, text: string, maxLength?: number): string {
  const addition = text.trim();
  if (!addition) return current;
  const base = current.trimEnd();
  const joined = base ? `${base} ${addition}` : addition;
  return maxLength ? joined.slice(0, maxLength) : joined;
}

type Phase = "idle" | "recording" | "working";

export function Dictate({ field, onText }: { field: string; onText: (text: string) => void }) {
  const enabled = useContext(SpeechContext);
  const [phase, setPhase] = useState<Phase>("idle");
  const [seconds, setSeconds] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const alive = useRef(true);
  // Immer den aktuellen Empfänger verwenden: während der Aufnahme kann weitergetippt werden.
  const latestOnText = useRef(onText);
  latestOnText.current = onText;

  const release = () => {
    window.clearInterval(timer.current);
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
    recorder.current = null;
  };

  useEffect(() => {
    alive.current = true;
    return () => {
      // Feld verlassen: Aufnahme verwerfen, Mikrofon freigeben
      alive.current = false;
      if (recorder.current && recorder.current.state !== "inactive") {
        recorder.current.ondataavailable = null;
        recorder.current.onstop = null;
        recorder.current.stop();
      }
      release();
    };
  }, []);

  if (!enabled) return null;

  const send = async (blob: Blob, mime: string) => {
    if (blob.size === 0) {
      setPhase("idle");
      setError("Es wurde nichts aufgenommen.");
      return;
    }
    setPhase("working");
    const form = new FormData();
    form.append("audio", blob, `aufnahme.${extension(mime)}`);
    try {
      const result = await api<{ text: string }>("/speech/transcribe", { method: "POST", form });
      if (!alive.current) return;
      if (result.text.trim()) latestOnText.current(result.text);
      else setError("Es wurde keine Sprache erkannt.");
    } catch (e) {
      if (alive.current)
        setError(e instanceof ApiError ? e.message : "Die Spracherkennung ist fehlgeschlagen.");
    } finally {
      if (alive.current) setPhase("idle");
    }
  };

  const start = async () => {
    setError(null);
    let media: MediaStream;
    try {
      media = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch {
      setError("Das Mikrofon ist nicht freigegeben. Bitte im Browser den Zugriff erlauben.");
      return;
    }
    if (!alive.current) {
      media.getTracks().forEach((t) => t.stop());
      return;
    }
    const mime = pickMime();
    const rec = new MediaRecorder(media, mime ? { mimeType: mime } : undefined);
    const chunks: Blob[] = [];
    rec.ondataavailable = (e) => {
      if (e.data.size > 0) chunks.push(e.data);
    };
    rec.onstop = () => {
      const type = rec.mimeType || mime || "audio/webm";
      release();
      void send(new Blob(chunks, { type }), type);
    };
    stream.current = media;
    recorder.current = rec;
    setSeconds(0);
    setPhase("recording");
    rec.start();
    const began = Date.now();
    timer.current = window.setInterval(() => {
      const elapsed = Math.floor((Date.now() - began) / 1000);
      setSeconds(elapsed);
      if (elapsed >= MAX_SECONDS && rec.state === "recording") rec.stop();
    }, 500);
  };

  const stop = () => {
    if (recorder.current?.state === "recording") recorder.current.stop();
  };

  const clock = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
  return (
    <div className="dictate">
      <button
        type="button"
        className={`small dictate-button${phase === "recording" ? " dictate-button--on" : ""}`}
        aria-pressed={phase === "recording"}
        aria-label={phase === "recording" ? `Aufnahme stoppen: ${field}` : `Diktieren: ${field}`}
        title="Die Aufnahme wird nur auf dem VAMIREO-Server in Text umgewandelt und nicht gespeichert."
        disabled={phase === "working"}
        onClick={() => (phase === "recording" ? stop() : void start())}
      >
        <IconMic size={18} />
        {phase === "idle" && "Diktieren"}
        {phase === "recording" && `Stopp (${clock})`}
        {phase === "working" && "Wird erkannt …"}
      </button>
      <span className="dictate-status" role="status">
        {phase === "recording" && "Aufnahme läuft – bitte sprechen."}
        {phase === "working" && "Der Text wird gleich eingefügt."}
      </span>
      {error && (
        <span className="dictate-error" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}
