import { can, type Me } from "../api";
import { AdminPermissions } from "./admin/AdminPermissions";
import { AdminMessageTemplates } from "./admin/AdminMessageTemplates";
import { AdminCategories } from "./admin/AdminCategories";
import { CatalogAdmin } from "./admin/CatalogAdmin";
import { AdminContactPersons } from "./admin/AdminContactPersons";
import { AdminContactRoles } from "./admin/AdminContactRoles";
import { AdminClients } from "./admin/AdminClients";
import { AdminDepartments } from "./admin/AdminDepartments";
import { AdminDirectory } from "./admin/AdminDirectory";
import { AdminOrg } from "./admin/AdminOrg";
import { AdminOrganization } from "./admin/AdminOrganization";
import { AdminMail } from "./admin/AdminMail";
import { AdminUsers } from "./admin/AdminUsers";
import { AdminAudit } from "./admin/AdminAudit";
import { AdminSettings } from "./admin/AdminSettings";
import { CsvImport } from "./admin/CsvImport";

export type AdminTab =
  | "clients"
  | "import"
  | "departments"
  | "org"
  | "categories"
  | "organization"
  | "contact-persons"
  | "contact-roles"
  | "client-doc-types"
  | "consent-purposes"
  | "phone-purposes"
  | "message-templates"
  | "permissions"
  | "users"
  | "directory"
  | "mail"
  | "settings"
  | "audit";

/** Wer einen Bereich sieht: feste Rolle oder Recht aus „Rollen & Rechte“. */
export const ACCESS: Record<AdminTab, { roles?: string[]; perms?: string[] }> = {
  clients: { perms: ["clients.manage"] },
  import: { perms: ["clients.csv"] },
  departments: { perms: ["departments.manage"] },
  org: { perms: ["groups.manage"] },
  categories: { perms: ["doc_categories.manage"] },
  "contact-persons": { perms: ["contacts.read", "contacts.edit"] },
  "contact-roles": { perms: ["contact_roles.manage"] },
  "client-doc-types": { perms: ["client_doc_types.manage"] },
  "consent-purposes": { perms: ["consent_purposes.manage"] },
  "phone-purposes": { perms: ["phone_purposes.manage"] },
  "message-templates": { perms: ["messages.templates.manage"] },
  // Sys-Bereich (HL-402, HL-404): nur die Systemadministration – lokale Konten mit Zwei-Faktor
  users: { roles: ["system_admin"] },
  permissions: { roles: ["system_admin"] },
  organization: { roles: ["system_admin"] },
  // AD: Übernahme durch die Systemadministration, Einstellungen/Test nur Verzeichnisadministration
  directory: { roles: ["system_admin", "directory_admin"] },
  // E-Mail-Warteschlange (HL-103): entscheidet die Systemadministration
  mail: { roles: ["system_admin"] },
  settings: { roles: ["system_admin"] },
  audit: { roles: ["system_admin"] },
};

export function mayOpen(me: Me, tab: AdminTab): boolean {
  const { roles, perms } = ACCESS[tab];
  return (
    (roles?.some((r) => me.roles.includes(r)) ?? false) || (perms ? can(me, ...perms) : false)
  );
}

/** Verwaltungsbereich; die Auswahl erfolgt über die linke Navigation. */
export function Admin({ me, tab, onMeChanged }: { me: Me; tab: AdminTab; onMeChanged?: () => void }) {
  // Nur Anzeige – die eigentliche Rechteprüfung macht das Backend.
  if (!mayOpen(me, tab)) {
    return (
      <p className="error" role="alert">
        Für diesen Bereich fehlt Ihnen die Berechtigung.
      </p>
    );
  }
  return (
    <div className="panel">
      {tab === "clients" && <AdminClients />}
      {tab === "import" && <CsvImport />}
      {tab === "departments" && <AdminDepartments />}
      {tab === "org" && <AdminOrg />}
      {tab === "categories" && <AdminCategories />}
      {tab === "organization" && <AdminOrganization />}
      {tab === "contact-persons" && <AdminContactPersons canEdit={can(me, "contacts.edit")} canArchive={can(me, "contacts.archive")} />}
      {tab === "contact-roles" && <AdminContactRoles />}
      {tab === "permissions" && <AdminPermissions onSaved={onMeChanged} />}
      {tab === "client-doc-types" && (
        <CatalogAdmin
          path="client-doc-types"
          title="Dokumentarten"
          intro="Arten von Dokumenten in der Klientenakte (z. B. Gesamtplan, Bescheid, Vertrag). Deaktivierte Arten bleiben an vorhandenen Dokumenten erhalten."
          newLabel="Neue Dokumentart"
          usageLabel="Dokumente"
          placeholder="z. B. Arbeitsvertrag"
        />
      )}
      {tab === "consent-purposes" && (
        <CatalogAdmin
          path="consent-purposes"
          title="Einwilligungszwecke"
          intro="Zwecke, für die Einwilligungen erfasst werden. Mit „System“ markierte Zwecke prüft die Software selbst (z. B. Profilfoto) und können nicht deaktiviert werden."
          newLabel="Neuer Einwilligungszweck"
          usageLabel="Erklärungen"
          placeholder="z. B. Veröffentlichung von Fotos in der Hauszeitung"
        />
      )}
      {tab === "phone-purposes" && (
        <CatalogAdmin
          path="phone-purposes"
          title="Rufnummernzwecke"
          intro="Zwecke, für die eine Rufnummer verwendet werden darf – zugleich die Anlässe für Mitteilungen. Mit „System“ markierte Zwecke kennt die Software (z. B. Notfallinfo: geht zusätzlich an Notfallkontakte) und können nicht deaktiviert werden."
          newLabel="Neuer Rufnummernzweck"
          usageLabel="Rufnummern"
          placeholder="z. B. Elterninformation"
        />
      )}
      {tab === "message-templates" && <AdminMessageTemplates />}
      {tab === "users" && <AdminUsers me={me} />}
      {tab === "directory" && <AdminDirectory me={me} />}
      {tab === "mail" && <AdminMail />}
      {tab === "settings" && <AdminSettings />}
      {tab === "audit" && <AdminAudit />}
    </div>
  );
}
