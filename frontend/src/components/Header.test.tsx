import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Me } from "../api";
import { Avatar, HeaderTools } from "./Header";
import { ProfileView } from "./Profile";

const ME: Me = {
  id: "u1",
  username: "anna.beispiel",
  display_name: "Anna Beispiel",
  roles: ["staff"],
  permissions: [],
  features: [],
  organization_name: "Musterorganisation gGmbH",
  avatar_version: null,
  must_change_password: false, csrf_token: "t",
};
const NOTES = {
  total: 3,
  notifications: [
    { key: "drafts", severity: "info", title: "Offene Entwürfe", text: "2 Dokumentationen sind noch im Entwurf.", count: 2, target: "drafts", items: [] },
    { key: "documents_due", severity: "warning", title: "Wiedervorlagen", text: "Ein Dokument ist fällig.", count: 1, target: "clients", items: [{ label: "Meyer, Monika (1)", client_id: "k1" }] },
  ],
};
const PROFILE = {
  username: "anna.beispiel", display_name: "Anna Beispiel", email: null, auth_source: "local",
  roles: ["Betreuungskraft"], has_avatar: false, avatar_version: null,
  groups: [{ id: "g1", name: "Tischlerei", department: "Werkstatt", since: "2026-11-01" }],
  organization_name: "Musterorganisation gGmbH",
};

const json = (b: unknown, status = 200) =>
  new Response(status === 204 ? null : JSON.stringify(b), { status, headers: { "Content-Type": "application/json" } });

afterEach(() => vi.restoreAllMocks());

describe("Seitenkopf", () => {
  it("zeigt Benutzer, Anzahl an der Glocke und springt zu Entwürfen bzw. Klient", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => json(NOTES));
    const onDrafts = vi.fn();
    const onClient = vi.fn();
    const onProfile = vi.fn();
    render(
      <HeaderTools me={ME} refreshKey="home" profileActive={false} onOpenProfile={onProfile} onOpenDrafts={onDrafts} onOpenClient={onClient} />,
    );
    expect(screen.getByText("Anna Beispiel")).toBeInTheDocument();
    const bell = await screen.findByRole("button", { name: "Benachrichtigungen: 3 Hinweise" });
    expect(screen.queryByRole("region", { name: "Benachrichtigungen" })).toBeNull();
    fireEvent.click(bell);
    expect(screen.getByRole("region", { name: "Benachrichtigungen" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Meine Entwürfe anzeigen" }));
    expect(onDrafts).toHaveBeenCalled();
    expect(screen.queryByRole("region", { name: "Benachrichtigungen" })).toBeNull(); // schließt sich

    fireEvent.click(bell);
    fireEvent.click(screen.getByRole("button", { name: "Meyer, Monika (1)" }));
    expect(onClient).toHaveBeenCalledWith("k1");

    fireEvent.click(screen.getByRole("button", { name: "Mein Profil und Einstellungen" }));
    expect(onProfile).toHaveBeenCalled();
  });

  it("zeigt ohne Hinweise keine Zahl und schließt mit Escape", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => json({ total: 0, notifications: [] }));
    render(
      <HeaderTools me={ME} refreshKey="home" profileActive onOpenProfile={() => {}} onOpenDrafts={() => {}} onOpenClient={() => {}} />,
    );
    const bell = screen.getByRole("button", { name: "Benachrichtigungen: keine" });
    fireEvent.click(bell);
    expect(await screen.findByText("Keine Hinweise – alles erledigt.")).toBeInTheDocument();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("region", { name: "Benachrichtigungen" })).toBeNull();
    expect(screen.getByRole("button", { name: "Mein Profil und Einstellungen" })).toHaveAttribute("aria-current", "page");
  });

  it("zeigt Initialen ohne Bild und das Bild mit Versionskennung", () => {
    const { container, rerender } = render(<Avatar me={{ display_name: "Anna Maria Beispiel", avatar_version: null }} />);
    expect(container.textContent).toBe("AB");
    rerender(<Avatar me={{ display_name: "Anna Beispiel", avatar_version: "1731400000" }} />);
    expect(container.querySelector("img")).toHaveAttribute("src", "/api/me/avatar?v=1731400000");
  });
});

describe("Mein Profil", () => {
  it("zeigt Gruppen und prüft die Passwort-Wiederholung, bevor etwas gesendet wird", async () => {
    const calls: { url: string; method: string; body?: string }[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      calls.push({ url: String(input), method: init?.method ?? "GET", body: init?.body as string });
      if (init?.method === "POST") return json(null, 204);
      return json(PROFILE);
    });
    render(<ProfileView onChanged={() => {}} />);
    expect(await screen.findByRole("cell", { name: "Tischlerei" })).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Aktuelles Passwort"), { target: { value: "Altes-Passwort-123" } });
    fireEvent.change(screen.getByLabelText(/^Neues Passwort mindestens/), { target: { value: "Neues-Passwort-2026" } });
    fireEvent.change(screen.getByLabelText("Neues Passwort wiederholen"), { target: { value: "anders" } });
    fireEvent.click(screen.getByRole("button", { name: "Passwort ändern" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("stimmen nicht überein");
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(0);

    fireEvent.change(screen.getByLabelText("Neues Passwort wiederholen"), { target: { value: "Neues-Passwort-2026" } });
    fireEvent.click(screen.getByRole("button", { name: "Passwort ändern" }));
    await waitFor(() => expect(screen.getByText(/Passwort geändert/)).toBeInTheDocument());
    const post = calls.find((c) => c.method === "POST")!;
    expect(post.url).toBe("/api/me/password");
    expect(JSON.parse(post.body!)).toEqual({ current_password: "Altes-Passwort-123", new_password: "Neues-Passwort-2026" });
    expect(screen.getByLabelText("Aktuelles Passwort")).toHaveValue(""); // Felder geleert
  });

  it("verweist bei Verzeichniskonten auf AD/LDAP", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () => json({ ...PROFILE, auth_source: "ldap" }));
    render(<ProfileView onChanged={() => {}} />);
    expect(await screen.findByText(/Verzeichnisdienst \(AD\/LDAP\)/)).toBeInTheDocument();
    expect(screen.queryByLabelText("Aktuelles Passwort")).toBeNull();
  });
});
