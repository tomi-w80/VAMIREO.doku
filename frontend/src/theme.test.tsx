import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Me } from "./api";
import { dueLabel, Home } from "./components/Home";
import { getTheme, initTheme, resolvedTheme, setTheme } from "./theme";

const ME: Me = {
  id: "u1", username: "anna", display_name: "Anna Beispiel", roles: ["staff"], permissions: [], features: [],
  organization_name: "Musterorganisation gGmbH", avatar_version: null, must_change_password: false, csrf_token: "t",
};
const json = (b: unknown) => new Response(JSON.stringify(b), { headers: { "Content-Type": "application/json" } });

beforeEach(() => {
  window.localStorage.clear();
  document.documentElement.removeAttribute("data-theme");
});
afterEach(() => vi.restoreAllMocks());

describe("Darstellung hell/dunkel/automatisch", () => {
  it("merkt sich die Wahl je Gerät und setzt sie am Dokument", () => {
    expect(getTheme()).toBe("auto");
    setTheme("dark");
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(window.localStorage.getItem("vamireo.theme")).toBe("dark");
    expect(resolvedTheme()).toBe("dark");
    setTheme("light");
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
    setTheme("auto"); // automatisch: kein Attribut, kein Eintrag – das Gerät entscheidet
    expect(document.documentElement.hasAttribute("data-theme")).toBe(false);
    expect(window.localStorage.getItem("vamireo.theme")).toBeNull();
  });

  it("folgt bei „automatisch“ der Einstellung des Geräts", () => {
    vi.stubGlobal("matchMedia", (q: string) => ({ matches: q.includes("dark"), addEventListener: () => {} }));
    expect(resolvedTheme("auto")).toBe("dark");
    expect(resolvedTheme("light")).toBe("light");
    vi.unstubAllGlobals();
  });

  it("wendet beim Start die gespeicherte Wahl an und ignoriert ungültige Werte", () => {
    window.localStorage.setItem("vamireo.theme", "dark");
    initTheme();
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    window.localStorage.setItem("vamireo.theme", "pink");
    expect(getTheme()).toBe("auto");
  });
});

describe("Dashboard", () => {
  it("zeigt Kennzahlen, Termine und Favoriten und springt an die richtigen Stellen", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith("/me/reminders"))
        return json([{ kind: "review", date: "2026-11-16", days: 3, title: "Bewilligungsbescheid", client_id: "k1", client_name: "Monika Meyer" }]);
      if (url.endsWith("/clients/overview"))
        return json({
          groups: [],
          clients: [
            { id: "k1", customer_number: "0815", first_name: "Monika", last_name: "Meyer", birth_date: null, department: null, photo_version: null, favorite: true, groups: [], last_documentation: null, due_documents: 1, open_drafts: 0, birthday: { date: "2026-11-15", days: 2, age: 41 } },
            { id: "k2", customer_number: "0816", first_name: "Peter", last_name: "Schulz", birth_date: null, department: null, photo_version: null, favorite: false, groups: [], last_documentation: null, due_documents: 0, open_drafts: 0, birthday: null },
          ],
        });
      return json([]);
    });
    const onOpenClient = vi.fn();
    const onOpenDrafts = vi.fn();
    render(<Home me={ME} onOpenDoc={() => {}} onNewDoc={() => {}} onSearch={() => {}} onOpenClients={() => {}} onOpenClient={onOpenClient} onOpenDrafts={onOpenDrafts} />);
    expect(screen.getByRole("heading", { name: "Guten Tag, Anna Beispiel" })).toBeInTheDocument();
    expect(screen.getByText("Musterorganisation gGmbH")).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: /1\s*anstehender Termin/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /2\s*zugeordnete Klienten/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /1\s*Geburtstag$/ })).toBeInTheDocument();
    // Termin führt zur Klientenakte
    fireEvent.click(screen.getByRole("button", { name: /Bewilligungsbescheid/ }));
    expect(onOpenClient).toHaveBeenCalledWith("k1");
    // Favoriten statt aller Klienten
    expect(screen.getByRole("heading", { name: "Meine Favoriten" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Peter Schulz/ })).toBeNull();
    await waitFor(() => expect(screen.getByRole("button", { name: /0\s*offene Entwürfe/ })).toBeInTheDocument());
    fireEvent.click(screen.getByRole("button", { name: /0\s*offene Entwürfe/ }));
    expect(onOpenDrafts).toHaveBeenCalled();
  });

  it("beschriftet Fälligkeiten verständlich", () => {
    expect(dueLabel({ kind: "review", days: 0 })).toBe("heute");
    expect(dueLabel({ kind: "review", days: 1 })).toBe("morgen");
    expect(dueLabel({ kind: "review", days: 5 })).toBe("in 5 Tagen");
    expect(dueLabel({ kind: "review", days: -2 })).toBe("seit 2 Tagen überfällig");
    expect(dueLabel({ kind: "expired", days: -1 })).toBe("seit gestern abgelaufen");
  });
});
