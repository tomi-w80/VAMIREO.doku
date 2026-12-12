import { MAX_AGE_HOURS, type OfflineProfile } from "../offline/store";
import { BrandHeader } from "./Brand";
import { QuickNote } from "./QuickNote";
import { Section } from "./admin/common";

/**
 * Ansicht ohne Verbindung zum Server (ADR 0007): Nur die Schnelldokumentation steht zur
 * Verfügung. Angezeigt wird, was beim letzten Kontakt zum Server verschlüsselt gemerkt wurde.
 */
export function OfflineView({
  profile,
  online,
  onRetry,
}: {
  profile: OfflineProfile;
  online: boolean;
  onRetry: () => void;
}) {
  return (
    <>
      <BrandHeader center={profile.organization_name}>
        <span className="offline-badge" role="status">
          Offline
        </span>
      </BrandHeader>
      <main id="main" className="app-main">
        <Section id="offline-info" title="Keine Verbindung zum Server">
          <p>
            Guten Tag, {profile.display_name}. VAMIREO.doku erreicht den Server gerade nicht. Sie können
            trotzdem eine <strong>Schnelldokumentation</strong> schreiben – sie wird auf diesem
            Gerät gespeichert und übertragen, sobald wieder Verbindung besteht.
          </p>
          <p className="muted small-text">
            Alle anderen Bereiche brauchen eine Verbindung. Ohne Kontakt zum Server ist diese
            Ansicht höchstens {MAX_AGE_HOURS} Stunden verfügbar.
          </p>
          <button type="button" className="small" onClick={onRetry}>
            {online ? "Erneut verbinden" : "Verbindung erneut prüfen"}
          </button>
        </Section>
        <Section id="home-quick" title="Schnelldokumentation">
          <QuickNote userId={profile.user_id} clients={profile.clients} online={false} />
        </Section>
      </main>
    </>
  );
}
