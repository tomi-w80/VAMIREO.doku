import { useEffect, useRef, useState } from "react";

export type PointerKind = "touch" | "pen" | "mouse";

type Props = {
  label: string;
  busy?: boolean;
  onSubmit: (dataUrl: string, pointer: PointerKind) => void;
  onCancel: () => void;
};

/**
 * Unterschriftsfeld (SIG-001): Finger, Stift oder Maus. Liefert ein PNG als Data-URL.
 * Die Prüfung (nicht leer, gültiges Bild) erfolgt zusätzlich im Backend.
 */
export function SignaturePad({ label, busy, onSubmit, onCancel }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drawing = useRef(false);
  const last = useRef<{ x: number; y: number } | null>(null);
  const [points, setPoints] = useState(0);
  const [pointer, setPointer] = useState<PointerKind>("mouse");

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ratio = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    canvas.width = Math.max(300, Math.round(rect.width * ratio));
    canvas.height = Math.round(200 * ratio);
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.lineWidth = 2.5 * ratio;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = "#111";
  }, []);

  const position = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current!;
    const rect = canvas.getBoundingClientRect();
    return {
      x: ((e.clientX - rect.left) / rect.width) * canvas.width,
      y: ((e.clientY - rect.top) / rect.height) * canvas.height,
    };
  };

  const start = (e: React.PointerEvent<HTMLCanvasElement>) => {
    e.preventDefault();
    canvasRef.current?.setPointerCapture(e.pointerId);
    drawing.current = true;
    last.current = position(e);
    if (e.pointerType === "touch" || e.pointerType === "pen" || e.pointerType === "mouse") {
      setPointer(e.pointerType);
    }
  };

  const move = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!drawing.current || !last.current) return;
    e.preventDefault();
    const ctx = canvasRef.current?.getContext("2d");
    if (!ctx) return;
    const p = position(e);
    ctx.beginPath();
    ctx.moveTo(last.current.x, last.current.y);
    ctx.lineTo(p.x, p.y);
    ctx.stroke();
    last.current = p;
    setPoints((n) => n + 1);
  };

  const end = () => {
    drawing.current = false;
    last.current = null;
  };

  const clear = () => {
    const canvas = canvasRef.current;
    canvas?.getContext("2d")?.clearRect(0, 0, canvas.width, canvas.height);
    setPoints(0);
  };

  const enough = points >= 10;

  return (
    <div className="signature-pad">
      <p id="sig-label" className="sig-label">
        {label}
      </p>
      <canvas
        ref={canvasRef}
        className="sig-canvas"
        role="img"
        aria-labelledby="sig-label"
        aria-describedby="sig-hint"
        onPointerDown={start}
        onPointerMove={move}
        onPointerUp={end}
        onPointerCancel={end}
        onPointerLeave={end}
      />
      <p id="sig-hint" className="muted">
        Mit Finger, Stift oder Maus im Feld unterschreiben. Elektronisch erfasste Unterschrift –
        keine qualifizierte elektronische Signatur.
      </p>
      <div className="button-row">
        <button
          type="button"
          className="primary"
          disabled={!enough || busy}
          onClick={() => onSubmit(canvasRef.current!.toDataURL("image/png"), pointer)}
        >
          Unterschrift übernehmen
        </button>
        <button type="button" className="small" onClick={clear} disabled={busy}>
          Feld leeren
        </button>
        <button type="button" className="small" onClick={onCancel} disabled={busy}>
          Abbrechen
        </button>
      </div>
    </div>
  );
}
