import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Me } from "../../api";
import { AdminUsers, generatePassword, MailNotice } from "./AdminUsers";

const json = (b: unknown, status = 200) =>
  new Response(JSON.stringify(b), {
    status,
    headers: { "Content-Type": "application/json" },
  });

const STATUS = {
  enabled: true,
  version: "0.17.0",
  announced_version: "0.17.0",
  recipients: 3,
  without_address: 1,
  own_address: true,
};

afterEach(() => vi.restoreAllMocks());

describe("Hinweis auf neue Versionen per E-Mail", () => {
  it("zeigt Empfängerzahlen und verschickt eine Testnachricht", async () => {
    const posts: string[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      if (init?.method === "POST") {
        posts.push(String(input));
        return new Response(null, { status: 204 });
      }
      return json(STATUS);
    });
    render(<MailNotice />);
    expect(await screen.findByText("eingeschaltet")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    fireEvent.click(
      screen.getByRole("button", { name: "Testnachricht an mich senden" }),
    );
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Testnachricht an Ihre eigene Adresse",
    );
    expect(posts).toHaveLength(1);
    expect(posts[0]).toContain("/admin/mail/test");
  });

  it("bietet ohne Einrichtung keine Testnachricht an", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(async () =>
      json({ ...STATUS, enabled: false }),
    );
    render(<MailNotice />);
    expect(await screen.findByText(/ausgeschaltet/)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Testnachricht an mich senden" }),
    ).toBeNull();
  });

  it("sperrt die Testnachricht ohne eigene Adresse und zeigt Fehler des Mailservers", async () => {
    let own = false;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (_input, init) => {
      if (init?.method === "POST")
        return json({ detail: "Der Mailserver ist nicht erreichbar." }, 502);
      return json({ ...STATUS, own_address: own });
    });
    const first = render(<MailNotice />);
    expect(
      await screen.findByRole("button", {
        name: "Testnachricht an mich senden",
      }),
    ).toBeDisabled();
    first.unmount();
    own = true;
    render(<MailNotice />);
    const button = await screen.findByRole("button", {
      name: "Testnachricht an mich senden",
    });
    await waitFor(() => expect(button).toBeEnabled());
    fireEvent.click(button);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "nicht erreichbar",
    );
  });
});

const ADMIN: Me = {
  id: "sys",
  username: "demo.admin",
  display_name: "Demo Administration",
  roles: ["system_admin"],
  permissions: [],
  features: [],
  organization_name: null,
  avatar_version: null,
  must_change_password: false,
  csrf_token: "t",
};

describe("Benutzer anlegen", () => {
  it("erzeugt sichere Startpasswörter", () => {
    const a = generatePassword();
    expect(a).toHaveLength(16);
    expect(a).not.toMatch(/[0O1lI]/);
    expect(generatePassword()).not.toBe(a);
  });

  it("verlangt die E-Mail-Adresse und zeigt das Ergebnis des Versands", async () => {
    const posts: unknown[] = [];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/admin/users") && init?.method === "POST") {
        posts.push(JSON.parse(String(init.body)));
        return json(
          {
            id: "n1",
            username: "neu.kollegin",
            display_name: "Erika Neumann",
            auth_source: "local",
            is_active: true,
            roles: ["staff"],
            last_login_at: null,
            email: "erika@example.org",
            must_change_password: true,
            mail_status: "disabled",
            mail_message: "Der E-Mail-Versand ist nicht eingerichtet – bitte die Zugangsdaten persönlich übergeben.",
          },
          201,
        );
      }
      if (url.endsWith("/admin/mail")) return json({ ...STATUS, enabled: false });
      return json([]);
    });
    render(<AdminUsers me={ADMIN} />);
    const email = screen.getByLabelText("E-Mail-Adresse");
    expect(email).toBeRequired();
    expect(email).toHaveAttribute("type", "email");
    fireEvent.change(screen.getByLabelText("Anzeigename"), { target: { value: "Erika Neumann" } });
    fireEvent.change(screen.getByLabelText(/Benutzername \(z/), { target: { value: "neu.kollegin" } });
    fireEvent.change(email, { target: { value: "erika@example.org" } });
    fireEvent.click(screen.getByRole("button", { name: "Passwort erzeugen" }));
    expect((screen.getByLabelText(/Startpasswort/) as HTMLInputElement).value).toHaveLength(16);
    expect(screen.getByLabelText(/per E-Mail senden/)).toBeChecked();
    fireEvent.click(screen.getByRole("button", { name: "Konto anlegen" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("persönlich übergeben");
    expect(posts[0]).toMatchObject({
      username: "neu.kollegin",
      email: "erika@example.org",
      send_welcome_mail: true,
      roles: ["staff"],
    });
  });
});
