import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Login } from "./Login";

const json = (b: unknown, status = 200) =>
  new Response(JSON.stringify(b), {
    status,
    headers: { "Content-Type": "application/json" },
  });

afterEach(() => vi.restoreAllMocks());

describe("Anmeldeseite mit Grafik", () => {
  it("zeigt links die Bedeutung von VAMIREO und rechts die Anmeldung", () => {
    const { container } = render(<Login notice={null} onLoggedIn={vi.fn()} />);
    const main = container.querySelector("main.login-page");
    expect(main).not.toBeNull();
    const art = main!.querySelector("figure.login-art");
    const panel = main!.querySelector(".login-panel");
    // Reihenfolge im Raster: Grafik zuerst (links), dann die Anmeldung (rechts)
    expect(art).not.toBeNull();
    expect(panel).not.toBeNull();
    expect(
      art!.compareDocumentPosition(panel!) & Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    // Grafik ist für Screenreader als Text vorhanden, das Bild selbst ist dekorativ
    expect(art!.querySelector("img")).toHaveAttribute("alt", "");
    expect(screen.getByText("V – Verantwortung")).toBeInTheDocument();
    expect(
      screen.getByText("Struktur, Transparenz und Sicherheit im Alltag"),
    ).toBeInTheDocument();
    // Formular steht in der rechten Spalte
    expect(panel!.querySelector("form")).not.toBeNull();
    expect(
      screen.getByRole("heading", { name: "Anmelden" }),
    ).toBeInTheDocument();
  });

  it("meldet sich an und gibt das Konto weiter", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      json({ id: "1", username: "leo.leitung" }),
    );
    const onLoggedIn = vi.fn();
    render(<Login notice={null} onLoggedIn={onLoggedIn} />);
    fireEvent.change(screen.getByLabelText("Benutzername"), {
      target: { value: "leo.leitung" },
    });
    fireEvent.change(screen.getByLabelText("Passwort"), {
      target: { value: "x" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Anmelden" }));
    await vi.waitFor(() => expect(onLoggedIn).toHaveBeenCalled());
  });

  it("zeigt bei falschen Daten einen Fehler und bleibt auf der Anmeldeseite", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      json({ detail: "Benutzername oder Passwort falsch." }, 401),
    );
    const onLoggedIn = vi.fn();
    render(<Login notice={null} onLoggedIn={onLoggedIn} />);
    fireEvent.change(screen.getByLabelText("Benutzername"), {
      target: { value: "leo.leitung" },
    });
    fireEvent.change(screen.getByLabelText("Passwort"), {
      target: { value: "falsch" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Anmelden" }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(onLoggedIn).not.toHaveBeenCalled();
    expect(
      screen.getByRole("heading", { name: "Anmelden" }),
    ).toBeInTheDocument();
  });
});
