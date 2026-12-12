import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ClientCard } from "../api";
import { birthdayLabel, lastDocLabel, MyClients, rememberClient } from "./MyClients";

const card = (over: Partial<ClientCard>): ClientCard => ({
  id: "k1",
  customer_number: "0815",
  first_name: "Monika",
  last_name: "Meyer",
  birth_date: "1985-03-14",
  department: "Werkstatt",
  photo_version: null,
  favorite: false,
  groups: [{ id: "g1", name: "Tischlerei" }],
  last_documentation: null,
  due_documents: 0,
  open_drafts: 0,
  birthday: null,
  ...over,
});

const CLIENTS: ClientCard[] = [
  card({}),
  card({ id: "k2", customer_number: "00816", first_name: "Peter", last_name: "Schulz", favorite: true, due_documents: 2, photo_version: "17" }),
  card({ id: "k3", customer_number: "0819", first_name: "Lisa", last_name: "Wolf", department: "Wohnen", groups: [{ id: "g2", name: "WG Am Markt" }], open_drafts: 1, birthday: { date: "2026-11-15", days: 3, age: 38 } }),
];
const OVERVIEW = { clients: CLIENTS, groups: [{ id: "g1", name: "Tischlerei" }, { id: "g2", name: "WG Am Markt" }] };

const json = (b: unknown, status = 200) =>
  new Response(status === 204 ? null : JSON.stringify(b), { status, headers: { "Content-Type": "application/json" } });

let calls: { url: string; method: string }[];
beforeEach(() => {
  window.localStorage.clear();
  calls = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    calls.push({ url: String(input), method: init?.method ?? "GET" });
    if (init?.method === "PUT" || init?.method === "DELETE") return json(null, 204);
    return json(OVERVIEW);
  });
});
afterEach(() => vi.restoreAllMocks());

const names = () => screen.getAllByRole("listitem").map((li) => within(li).getByText(/^[A-Z].* (Meyer|Schulz|Wolf)$/).textContent);

function renderPage(onOpen = vi.fn(), onNewDoc = vi.fn()) {
  render(<MyClients userId="u1" onOpen={onOpen} onNewDoc={onNewDoc} />);
  return { onOpen, onNewDoc };
}

describe("Meine Klienten", () => {
  it("zeigt Favoriten zuerst, Kennzahlen, Foto oder Platzhalter und Kundennummer als Text", async () => {
    renderPage();
    expect(await screen.findByText("3 zugeordnete Klienten")).toBeInTheDocument();
    expect(names()).toEqual(["Peter Schulz", "Monika Meyer", "Lisa Wolf"]);
    expect(screen.getByText("Kundennr. 00816")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Fällig/ })).toHaveTextContent("1");
    expect(screen.getByRole("button", { name: /^Offene Hinweise/ })).toHaveTextContent("1");
    expect(screen.getByRole("button", { name: /^Geburtstage/ })).toHaveTextContent("1");
    expect(screen.getByText("2 Dokumente fällig")).toBeInTheDocument();
    expect(screen.getByText("Geburtstag in 3 Tagen (wird 38)")).toBeInTheDocument();
    const photos = document.querySelectorAll("img.client-photo");
    expect(photos).toHaveLength(1);
    expect(photos[0]).toHaveAttribute("src", "/api/clients/k2/photo?v=17");
    expect(document.querySelectorAll(".client-photo--placeholder")).toHaveLength(2);
  });

  it("filtert nach Favoriten, Kachel, Gruppe und Suche", async () => {
    renderPage();
    await screen.findByText("3 zugeordnete Klienten");
    fireEvent.click(screen.getByRole("button", { name: "Favoriten (1)" }));
    expect(names()).toEqual(["Peter Schulz"]);
    fireEvent.click(screen.getByRole("button", { name: /^Geburtstage/ }));
    expect(names()).toEqual(["Lisa Wolf"]);
    fireEvent.click(screen.getByRole("button", { name: /^Geburtstage/ })); // erneut = Filter aus
    expect(names()).toHaveLength(3);
    fireEvent.change(screen.getByLabelText("Gruppe"), { target: { value: "g1" } });
    expect(names()).toEqual(["Peter Schulz", "Monika Meyer"]);
    fireEvent.change(screen.getByLabelText("Suche nach Name oder Kundennummer"), { target: { value: "00816" } });
    expect(names()).toEqual(["Peter Schulz"]);
    fireEvent.change(screen.getByLabelText("Suche nach Name oder Kundennummer"), { target: { value: "xyz" } });
    expect(screen.getByText("Keine Treffer.")).toBeInTheDocument();
  });

  it("setzt und entfernt Favoriten über den Server", async () => {
    renderPage();
    await screen.findByText("3 zugeordnete Klienten");
    const star = screen.getByRole("button", { name: "Favorit: Monika Meyer" });
    expect(star).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(star);
    await waitFor(() => expect(calls).toContainEqual({ url: "/api/clients/k1/favorite", method: "PUT" }));
    expect(screen.getByRole("button", { name: "Favorit: Monika Meyer" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Favoriten (2)" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Favorit: Peter Schulz" }));
    await waitFor(() => expect(calls).toContainEqual({ url: "/api/clients/k2/favorite", method: "DELETE" }));
  });

  it("nimmt den Stern zurück, wenn das Speichern scheitert", async () => {
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (_input, init) =>
      init?.method === "PUT" ? json({ detail: "Nicht gefunden." }, 404) : json(OVERVIEW),
    );
    renderPage();
    await screen.findByText("3 zugeordnete Klienten");
    fireEvent.click(screen.getByRole("button", { name: "Favorit: Monika Meyer" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Favorit konnte nicht gespeichert");
    expect(screen.getByRole("button", { name: "Favorit: Monika Meyer" })).toHaveAttribute("aria-pressed", "false");
  });

  it("öffnet Klienten, merkt sie für „Zuletzt geöffnet“ und startet eine Dokumentation", async () => {
    rememberClient("u1", "k3");
    const { onOpen, onNewDoc } = renderPage();
    await screen.findByText("3 zugeordnete Klienten");
    fireEvent.click(screen.getByRole("button", { name: "Zuletzt geöffnet" }));
    expect(names()).toEqual(["Lisa Wolf"]);
    fireEvent.click(screen.getByRole("button", { name: /Lisa Wolf Kundennr/ }));
    expect(onOpen).toHaveBeenCalledWith("k3");
    fireEvent.click(screen.getByRole("button", { name: "Dokumentation erstellen: Lisa Wolf" }));
    expect(onNewDoc).toHaveBeenCalledWith("k3");
    // andere Person am selben Gerät sieht diese Liste nicht
    expect(JSON.parse(window.localStorage.getItem("vamireo.recent.u1")!)).toEqual(["k3"]);
    expect(window.localStorage.getItem("vamireo.recent.u2")).toBeNull();
  });

  it("schaltet auf die Listenansicht um und merkt sich das", async () => {
    renderPage();
    await screen.findByText("3 zugeordnete Klienten");
    fireEvent.click(screen.getByRole("button", { name: "Listenansicht" }));
    expect(screen.getByRole("table")).toBeInTheDocument();
    expect(screen.getByText("Schulz, Peter")).toBeInTheDocument();
    expect(window.localStorage.getItem("vamireo.clients.view")).toBe("list");
  });

  it("beschriftet letzte Dokumentation und Geburtstage verständlich", () => {
    expect(lastDocLabel(null, "2026-11-12")).toEqual({ text: "noch keine", tone: "none" });
    expect(lastDocLabel("2026-11-12", "2026-11-12").text).toBe("Heute");
    expect(lastDocLabel("2026-11-11", "2026-11-12").text).toBe("Gestern");
    expect(lastDocLabel("2026-11-09", "2026-11-12").text).toBe("vor 3 Tagen");
    expect(lastDocLabel("2026-10-01", "2026-11-12").text).toBe("01.10.2026");
    expect(birthdayLabel({ date: "", days: 0, age: 41 })).toBe("Geburtstag heute (41)");
    expect(birthdayLabel({ date: "", days: 1, age: 41 })).toBe("Geburtstag morgen (wird 41)");
    expect(birthdayLabel({ date: "", days: -1, age: 41 })).toBe("Geburtstag gestern (41)");
    expect(birthdayLabel({ date: "", days: -5, age: 41 })).toBe("Geburtstag vor 5 Tagen (41)");
  });
});
