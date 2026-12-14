import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { messageErrorLabel } from "../api";
import { PhonesSection } from "./akte/PhonesSection";
import { Messages, renderTemplate } from "./Messages";

const OVERVIEW = {
  groups: [{ id: "g1", name: "ABW" }],
  clients: [{ id: "k1", customer_number: "0815", first_name: "Monika", last_name: "Meyer" }],
};
const TEMPLATES = [
  {
    id: "t1", name: "Fahrdienst fällt aus", purpose: { id: "p1", name: "Notfallinfo", key: "emergency" },
    whatsapp_name: "fahrdienst_ausfall", language: "de", body: "Der Fahrdienst fällt heute wegen {{1}} aus.", param_count: 1, is_active: true,
  },
];
const PREVIEW = {
  target_label: "Gruppe ABW",
  clients: 2,
  recipients: [
    { key: "k1||+491701111111", client_id: "k1", client_name: "Monika Meyer", name: "Monika Meyer", relation: "Klient", number: "+491701111111" },
    { key: "k1|c1|+491715550001", client_id: "k1", client_name: "Monika Meyer", name: "Hans Beispielbetreuer", relation: "Gesetzliche Betreuung", number: "+491715550001" },
  ],
  without: ["Peter Schulz"],
};
const BATCH = {
  id: "b1", created_at: "2026-11-13T08:00:00Z", purpose: "Notfallinfo", template_name: "Fahrdienst fällt aus",
  body: "Der Fahrdienst fällt heute wegen Glatteis aus.", target_label: "Gruppe ABW", total: 1,
  counts: { queued: 0, sent: 1, delivered: 0, read: 0, failed: 0 },
  recipients: [{ client_name: "Monika Meyer", name: "Hans Beispielbetreuer", number: "+491715550001", status: "sent", error_code: null }],
};

const json = (b: unknown, status = 200) =>
  new Response(JSON.stringify(b), { status, headers: { "Content-Type": "application/json" } });

let posts: { url: string; body: unknown }[];
let templates: unknown[];
beforeEach(() => {
  posts = [];
  templates = TEMPLATES;
  vi.spyOn(window, "confirm").mockReturnValue(true);
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = String(input);
    if (init?.method === "POST" || init?.method === "PUT") posts.push({ url, body: JSON.parse(String(init.body)) });
    if (url.endsWith("/clients/overview")) return json(OVERVIEW);
    if (url.endsWith("/message-templates")) return json(templates);
    if (url.endsWith("/messages/preview")) return json(PREVIEW);
    if (url.endsWith("/messages") && init?.method === "POST") return json(BATCH, 201);
    if (url.endsWith("/messages")) return json([]);
    if (url.endsWith("/phone-purposes")) return json([{ id: "p1", name: "Notfallinfo", is_active: true, key: "emergency", usage: 0 }]);
    if (url.includes("/phones") && init?.method === "POST") return json({}, 201);
    if (url.includes("/phones")) return json([]);
    return json(BATCH);
  });
});
afterEach(() => vi.restoreAllMocks());

async function compose() {
  await screen.findByRole("option", { name: "ABW" });
  fireEvent.change(screen.getByLabelText("Gruppe"), { target: { value: "g1" } });
  fireEvent.change(screen.getByLabelText(/^Vorlage/), { target: { value: "t1" } });
  fireEvent.change(screen.getByLabelText(/^Angabe 1/), { target: { value: "Glatteis" } });
}

describe("Mitteilungen", () => {
  it("verweist ohne Vorlagen auf VAMIREO.doku → Kataloge, nicht auf sys", async () => {
    templates = [];
    render(<Messages enabled />);
    const hint = await screen.findByText(/Es gibt noch keine Vorlagen/);
    expect(hint).toHaveTextContent("VAMIREO.doku → Kataloge → Nachrichtenvorlagen");
    expect(hint).not.toHaveTextContent("VAMIREO.sys");
  });

  it("zeigt den Hinweis nicht, wenn Vorlagen vorhanden sind", async () => {
    render(<Messages enabled />);
    await screen.findByRole("option", { name: "ABW" });
    await screen.findByRole("option", { name: "Fahrdienst fällt aus (Notfallinfo)" });
    expect(screen.queryByText(/Es gibt noch keine Vorlagen/)).toBeNull();
  });

  it("zeigt Empfänger, lässt abwählen und sendet nur die Auswahl", async () => {
    render(<Messages enabled />);
    await compose();
    expect(screen.getByLabelText("Vorschau des Textes")).toHaveTextContent("Der Fahrdienst fällt heute wegen Glatteis aus.");
    fireEvent.click(screen.getByRole("button", { name: "Empfänger anzeigen" }));
    expect(await screen.findByText(/2 von 2 ausgewählt/)).toBeInTheDocument();
    expect(screen.getByText(/Nicht erreichbar \(1\): Peter Schulz/)).toBeInTheDocument();
    expect(posts[0]).toEqual({ url: "/api/messages/preview", body: { purpose_id: "p1", target: { kind: "group", group_id: "g1" } } });

    fireEvent.click(screen.getByRole("checkbox", { name: /Monika Meyer · Klient/ }));
    fireEvent.click(screen.getByRole("button", { name: "An 1 Empfänger senden" }));
    await waitFor(() => expect(screen.getByText(/Gesendet an Gruppe ABW/)).toBeInTheDocument());
    expect(posts[1]).toEqual({
      url: "/api/messages",
      body: {
        template_id: "t1",
        params: ["Glatteis"],
        target: { kind: "group", group_id: "g1" },
        selected: ["k1|c1|+491715550001"],
      },
    });
    expect(window.confirm).toHaveBeenCalled();
  });

  it("sendet nicht, solange Angaben fehlen oder der Versand nicht eingerichtet ist", async () => {
    const { unmount } = render(<Messages enabled />);
    await screen.findByRole("option", { name: "ABW" });
    fireEvent.change(screen.getByLabelText("Gruppe"), { target: { value: "g1" } });
    fireEvent.change(screen.getByLabelText(/^Vorlage/), { target: { value: "t1" } });
    fireEvent.click(screen.getByRole("button", { name: "Empfänger anzeigen" }));
    expect(await screen.findByRole("button", { name: "An 2 Empfänger senden" })).toBeDisabled();
    unmount();

    render(<Messages enabled={false} />);
    await compose();
    expect(screen.getByText(/noch nicht eingerichtet/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Empfänger anzeigen" }));
    expect(await screen.findByRole("button", { name: "An 2 Empfänger senden" })).toBeDisabled();
  });

  it("wählt einen Klienten vor, wenn die Seite aus der Akte geöffnet wird", async () => {
    render(<Messages enabled initialClientId="k1" />);
    expect(await screen.findByRole("option", { name: "Meyer, Monika (0815)" })).toBeInTheDocument();
    expect(screen.getByLabelText("Klient")).toHaveValue("k1");
  });

  it("füllt Platzhalter und übersetzt Fehlercodes", () => {
    expect(renderTemplate("A {{1}} B {{2}}", ["x", ""])).toBe("A x B …");
    expect(messageErrorLabel("meta_131026")).toMatch(/nicht erreichbar/);
    expect(messageErrorLabel("meta_999")).toBe("Fehler 999");
    expect(messageErrorLabel(null)).toBe("");
  });
});

describe("Telefonnummern in der Akte", () => {
  it("legt eine Nummer mit Zweck und WhatsApp-Freigabe an", async () => {
    render(<PhonesSection clientId="k1" canEdit />);
    fireEvent.click(await screen.findByRole("button", { name: "+ Telefonnummer" }));
    fireEvent.change(screen.getByLabelText(/^Rufnummer/), { target: { value: "0170 1234567" } });
    fireEvent.click(await screen.findByRole("checkbox", { name: "Notfallinfo" }));
    fireEvent.click(screen.getByRole("checkbox", { name: /per WhatsApp informiert/ }));
    fireEvent.click(screen.getByRole("button", { name: "Speichern" }));
    await waitFor(() =>
      expect(posts).toContainEqual({
        url: "/api/clients/k1/phones",
        body: { number: "0170 1234567", label: null, whatsapp_ok: true, note: null, purpose_ids: ["p1"] },
      }),
    );
  });

  it("zeigt ohne Recht keine Bearbeitung und ohne Senderecht keinen Versand-Knopf", async () => {
    render(<PhonesSection clientId="k1" canEdit={false} />);
    expect(await screen.findByText("Keine Telefonnummern hinterlegt.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "+ Telefonnummer" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Mitteilung senden" })).toBeNull();
  });
});
