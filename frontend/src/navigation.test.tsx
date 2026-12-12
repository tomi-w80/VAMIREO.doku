import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { Me } from "./api";
import { NAV } from "./App";
import { Sidebar, type NavItem } from "./components/Sidebar";

const me = (roles: string[], permissions: string[] = []): Me => ({
  id: "u",
  username: "monika.meyer",
  display_name: "Monika Meyer",
  roles,
  permissions,
  features: [],
  organization_name: null,
  avatar_version: null,
  must_change_password: false,
  csrf_token: "t",
});

function show(roles: string[], active = "home", permissions: string[] = []) {
  window.localStorage.clear();
  render(
    <Sidebar me={me(roles, permissions)} items={NAV} active={active} open onNavigate={() => {}} onLogout={() => {}} />,
  );
  return screen.getByRole("navigation", { name: "Hauptnavigation" });
}

const ids = (items: NavItem[]): string[] => items.flatMap((i) => [i.id, ...ids(i.children ?? [])]);

describe("Hauptnavigation von VAMIREO.doku (HL-101, TA-N01)", () => {
  it("hat nur die Reiter doku und sys", () => {
    expect(NAV.map((item) => item.short)).toEqual(["doku", "sys"]);
    show(["staff"]);
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["doku", "sys"]);
  });

  it("enthält keine Menüpunkte aus VAMIREO.erp oder VAMIREO.project", () => {
    expect(ids(NAV).filter((id) => id.startsWith("erp") || id.startsWith("project"))).toEqual([]);
  });

  it("zeigt der Systemadministration den E-Mail-Versand unter sys", () => {
    const nav = show(["system_admin"], "admin:mail");
    expect(screen.getByRole("tab", { name: /sys/ })).toHaveAttribute("aria-selected", "true");
    expect(within(nav).getByRole("button", { name: "E-Mail-Versand" })).toHaveAttribute("aria-current", "page");
  });

  it("zeigt den E-Mail-Versand ohne Systemadministration nicht", () => {
    const nav = show(["staff"]);
    fireEvent.click(screen.getByRole("tab", { name: /sys/ }));
    expect(within(nav).queryByRole("button", { name: "E-Mail-Versand" })).toBeNull();
  });
});
