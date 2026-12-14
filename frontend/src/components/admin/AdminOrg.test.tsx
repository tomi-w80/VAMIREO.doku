import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AdminOrg } from "./AdminOrg";

const GROUPS = [
  { id: "g1", name: "Tischlerei", department_id: "d1", department: "Werkstatt", is_active: true },
  { id: "g2", name: "Garten", department_id: "d1", department: "Werkstatt", is_active: true },
];
const client = (id: string, nr: string, last: string) => ({
  id, customer_number: nr, first_name: "Test", last_name: last, birth_date: null,
  department: null, is_active: true, has_photo: false, version: 1,
});
const CLIENTS = [client("k1", "0815", "Meyer"), client("k2", "0816", "Schulz"), client("k3", "0817", "Wolf")];
const STAFF = [{ id: "u1", username: "anna", display_name: "Anna Beispiel" }];
const NOW = "2026-11-01T08:00:00Z";
const ASSIGNMENTS = [
  { id: "a1", kind: "client-group", client_id: "k1", group_id: "g1", valid_from: NOW },
  { id: "a2", kind: "client-group", client_id: "k2", group_id: "g2", valid_from: NOW },
  { id: "a3", kind: "user-group", user_id: "u1", group_id: "g1", valid_from: NOW },
];

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

function mockApi(departments: unknown[] = [{ id: "d1", name: "Werkstatt", is_active: true }]) {
  const posts: unknown[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    if (init?.method === "POST" && url.endsWith("/admin/assignments")) {
      const body = JSON.parse(String(init.body));
      posts.push(body);
      return body.client_id === "k3" ? json({ detail: "Diese Zuordnung besteht bereits." }, 409) : json({ id: "n" }, 201);
    }
    if (url.includes("/admin/groups")) return json(GROUPS);
    if (url.includes("/admin/clients")) return json(CLIENTS);
    if (url.includes("/admin/staff")) return json(STAFF);
    if (url.includes("/admin/assignments")) return json(ASSIGNMENTS);
    if (url.includes("/admin/departments")) return json(departments);
    return json({ detail: "unbekannt" }, 404);
  });
  return posts;
}

afterEach(() => vi.restoreAllMocks());

describe("Gruppen & Zuordnungen", () => {
  it("zeigt Anzahl je Gruppe und springt gefiltert zu den Klienten", async () => {
    mockApi();
    render(<AdminOrg />);
    const btn = await screen.findByRole("button", { name: "Klienten der Gruppe Tischlerei anzeigen" });
    expect(btn).toHaveTextContent("1");
    fireEvent.click(btn);
    expect(screen.getByRole("tab", { name: "Klient / Gruppe" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("Meyer, Test (0815)")).toBeInTheDocument();
    expect(screen.queryByText("Schulz, Test (0816)")).toBeNull();
    expect(screen.getByText("1 Zuordnung")).toBeInTheDocument();
  });

  it("gliedert nach Gruppe und durchsucht nach Kundennummer", async () => {
    mockApi();
    render(<AdminOrg />);
    await screen.findByText("Tischlerei");
    fireEvent.click(screen.getByRole("tab", { name: "Klient / Gruppe" }));
    expect(screen.getAllByRole("columnheader").map((h) => h.textContent)).toEqual(
      expect.arrayContaining([expect.stringContaining("Garten"), expect.stringContaining("Tischlerei")]),
    );
    fireEvent.change(screen.getByLabelText("Zuordnungen durchsuchen"), { target: { value: "0816" } });
    expect(screen.getByText("Schulz, Test (0816)")).toBeInTheDocument();
    expect(screen.queryByText("Meyer, Test (0815)")).toBeNull();
  });

  it("ordnet mehrere Klienten zu, bietet Zugeordnete nicht an und meldet Fehler", async () => {
    const posts = mockApi();
    render(<AdminOrg />);
    await screen.findByText("Tischlerei");
    fireEvent.click(screen.getByRole("tab", { name: "Klient / Gruppe" }));
    fireEvent.click(screen.getByRole("button", { name: "+ Zuordnungen anlegen" }));
    fireEvent.change(screen.getByLabelText("Gruppe"), { target: { value: "g1" } });
    const list = screen.getByRole("list", { name: "Auswahlliste" });
    // Meyer ist schon in der Tischlerei
    expect(within(list).queryByText("Meyer, Test (0815)")).toBeNull();
    fireEvent.click(screen.getByLabelText(/Alle angezeigten auswählen \(2\)/));
    fireEvent.click(screen.getByRole("button", { name: "2 Zuordnungen anlegen" }));
    await waitFor(() => expect(screen.getByText("1 Zuordnung angelegt.")).toBeInTheDocument());
    expect(screen.getByRole("alert")).toHaveTextContent("Wolf, Test (0817): Diese Zuordnung besteht bereits.");
    expect(posts).toEqual([
      { kind: "client-group", group_id: "g1", client_id: "k2" },
      { kind: "client-group", group_id: "g1", client_id: "k3" },
    ]);
  });

  it("filtert nach dem Import auf Klienten ohne Gruppe", async () => {
    const posts = mockApi();
    render(<AdminOrg />);
    await screen.findByText("Tischlerei");
    fireEvent.click(screen.getByRole("tab", { name: "Klient / Gruppe" }));
    fireEvent.click(screen.getByRole("button", { name: "+ Zuordnungen anlegen" }));
    fireEvent.change(screen.getByLabelText("Gruppe"), { target: { value: "g1" } });
    const list = screen.getByRole("list", { name: "Auswahlliste" });
    // Schulz ist im Garten – ohne Filter angeboten
    expect(within(list).getByText("Schulz, Test (0816)")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText(/Nur Klienten ohne Gruppe/));
    expect(within(list).queryByText("Schulz, Test (0816)")).toBeNull();
    expect(within(list).getByText("Wolf, Test (0817)")).toBeInTheDocument();
    fireEvent.click(screen.getByLabelText(/Alle angezeigten auswählen \(1\)/));
    fireEvent.click(screen.getByRole("button", { name: "1 Zuordnung anlegen" }));
    await waitFor(() => expect(posts).toEqual([{ kind: "client-group", group_id: "g1", client_id: "k3" }]));
  });

  it("bietet den Filter nur bei Gruppenzuordnungen an", async () => {
    mockApi();
    render(<AdminOrg />);
    await screen.findByText("Tischlerei");
    fireEvent.click(screen.getByRole("tab", { name: "Mitarbeiter / Klient (direkt)" }));
    fireEvent.click(screen.getByRole("button", { name: "+ Zuordnungen anlegen" }));
    fireEvent.change(screen.getByLabelText("Mitarbeiter"), { target: { value: "u1" } });
    expect(screen.queryByLabelText(/ohne Gruppe/)).toBeNull();
  });

  it("verweist ohne Fachbereiche auf VAMIREO.doku → Kataloge, nicht auf sys", async () => {
    mockApi([]);
    render(<AdminOrg />);
    const hint = await screen.findByText(/Es sind noch keine Fachbereiche angelegt/);
    expect(hint).toHaveTextContent("VAMIREO.doku → Kataloge → Fachbereiche");
    expect(hint).not.toHaveTextContent("VAMIREO.sys");
  });

  it("zeigt den Hinweis nicht, wenn Fachbereiche vorhanden sind", async () => {
    mockApi();
    render(<AdminOrg />);
    await screen.findByRole("button", { name: "Klienten der Gruppe Tischlerei anzeigen" });
    expect(screen.queryByText(/Es sind noch keine Fachbereiche angelegt/)).toBeNull();
  });
});
