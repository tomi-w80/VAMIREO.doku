import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";

const ME = {
  id: "u1",
  username: "anna.beispiel",
  display_name: "Anna Beispiel",
  roles: ["staff"],
  permissions: ["contacts.read", "contacts.edit", "record.consents.edit"],
  features: [],
  organization_name: "Musterorganisation gGmbH",
  avatar_version: null,
  must_change_password: false,
  csrf_token: "csrf-123",
};
const CLIENTS = [
  {
    id: "k1",
    customer_number: "0815",
    first_name: "Monika",
    last_name: "Meyer",
    birth_date: "1985-03-14",
    department: "Werkstatt",
  },
];

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

/** Simuliert die API: nicht angemeldet, bis /auth/login aufgerufen wurde. */
function mockApi() {
  let loggedIn = false;
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    if (url.endsWith("/auth/me")) return loggedIn ? json(ME) : json({ detail: "x" }, 401);
    if (url.endsWith("/auth/login")) {
      const body = JSON.parse(String(init?.body));
      if (body.password !== "richtig") {
        return json({ detail: "Benutzername oder Passwort ist falsch." }, 401);
      }
      loggedIn = true;
      return json(ME);
    }
    if (url.includes("/clients/overview"))
      return json({
        groups: [],
        clients: CLIENTS.map((c) => ({
          ...c,
          photo_version: null,
          favorite: false,
          groups: [],
          last_documentation: null,
          due_documents: 0,
          open_drafts: 0,
          birthday: null,
        })),
      });
    if (url.includes("/me/notifications")) return json({ total: 0, notifications: [] });
    if (url.includes("/clients")) return json(CLIENTS);
    if (url.endsWith("/auth/logout")) {
      loggedIn = false;
      return new Response(null, { status: 204 });
    }
    return json({ detail: "unbekannt" }, 404);
  });
}

afterEach(() => vi.restoreAllMocks());

async function login(password: string) {
  fireEvent.change(await screen.findByLabelText("Benutzername"), {
    target: { value: "anna.beispiel" },
  });
  fireEvent.change(screen.getByLabelText("Passwort"), { target: { value: password } });
  fireEvent.click(screen.getByRole("button", { name: "Anmelden" }));
}

describe("App", () => {
  it("zeigt die Anmeldung, wenn niemand angemeldet ist", async () => {
    mockApi();
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Anmelden" })).toBeInTheDocument();
  });

  it("zeigt Fehlermeldung bei falschem Passwort", async () => {
    mockApi();
    render(<App />);
    await login("falsch");
    expect(await screen.findByRole("alert")).toHaveTextContent("falsch");
  });

  it("zeigt nach Anmeldung die Übersicht mit Entwürfen und Schnelldokumentation (UI-003)", async () => {
    mockApi();
    render(<App />);
    await login("richtig");
    expect(await screen.findByRole("heading", { name: "Guten Tag, Anna Beispiel" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Offene Entwürfe" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Schnelldokumentation" })).toBeInTheDocument();
    expect(screen.getByRole("navigation", { name: "Hauptnavigation" })).toBeInTheDocument();
  });

  it("zeigt „Meine Klienten“ mit Kundennummer als Text", async () => {
    mockApi();
    render(<App />);
    await login("richtig");
    fireEvent.click((await screen.findAllByRole("button", { name: "Meine Klienten" }))[0]);
    expect(await screen.findByText("Monika Meyer")).toBeInTheDocument();
    expect(screen.getByText("Kundennr. 0815")).toBeInTheDocument(); // führende Null bleibt
    expect(screen.queryByRole("button", { name: "Verwaltung" })).not.toBeInTheDocument();
  });

  it("sendet das CSRF-Token beim Abmelden", async () => {
    const fetchMock = mockApi();
    render(<App />);
    await login("richtig");
    fireEvent.click(await screen.findByRole("button", { name: "Abmelden" }));
    expect(await screen.findByText("Sie wurden abgemeldet.")).toBeInTheDocument();
    const logoutCall = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/auth/logout"));
    const headers = logoutCall?.[1]?.headers as Record<string, string>;
    expect(headers["X-CSRF-Token"]).toBe("csrf-123");
  });
});
