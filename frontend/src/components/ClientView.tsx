import { useEffect, useState } from "react";
import { api, ApiError, can, formatAddress, formatDate, type ClientDetail, type DocSummary, type Me } from "../api";
import { ConsentsPanel } from "./akte/ConsentsPanel";
import { DocumentsPanel } from "./akte/DocumentsPanel";
import { NotesPanel } from "./akte/NotesPanel";
import { PhonesSection } from "./akte/PhonesSection";
import { ContactsSection } from "./ContactsSection";
import { DocCard } from "./docs/DocCard";

type Tab = "overview" | "docs" | "files" | "consents";
const TABS: { id: Tab; label: string }[] = [
  { id: "overview", label: "Überblick" },
  { id: "docs", label: "Dokumentation" },
  { id: "files", label: "Dokumente" },
  { id: "consents", label: "Einwilligungen" },
];

type Props = {
  me: Me;
  id: string;
  onBack: () => void;
  onOpenDoc: (id: string) => void;
  onNewDoc: (clientId: string) => void;
  onMessage: (clientId: string) => void;
};

export function ClientView({ me, id, onBack, onOpenDoc, onNewDoc, onMessage }: Props) {
  const [tab, setTab] = useState<Tab>("overview");
  const [client, setClient] = useState<ClientDetail | null>(null);
  const [docs, setDocs] = useState<DocSummary[] | null>(null);
  const [period, setPeriod] = useState({ from: "", to: "" });
  const reportParams = new URLSearchParams();
  if (period.from) reportParams.set("date_from", period.from);
  if (period.to) reportParams.set("date_to", period.to);
  const reportUrl = `/api/clients/${encodeURIComponent(id)}/report.pdf${reportParams.size ? `?${reportParams}` : ""}`;
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<ClientDetail>(`/clients/${encodeURIComponent(id)}`)
      .then(setClient)
      .catch((e) =>
        setError(
          e instanceof ApiError && e.status === 404
            ? "Klient nicht gefunden oder keine Berechtigung."
            : "Fehler beim Laden.",
        ),
      );
    // Dokumentationsverlauf des Klienten (KL-003) – gleiche Zugriffsprüfung im Backend
    api<DocSummary[]>(`/documentations?client_id=${encodeURIComponent(id)}&limit=100`)
      .then(setDocs)
      .catch(() => setDocs([]));
  }, [id]);

  return (
    <section className="card" aria-labelledby="client-title">
      <button type="button" className="link" onClick={onBack}>
        ← Zurück zu „Meine Klienten“
      </button>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!client && !error && <p role="status">Wird geladen …</p>}
      {client && (
        <>
          <div className="client-head">
            {client.has_photo && (
              <img
                className="photo"
                src={`/api/clients/${encodeURIComponent(client.id)}/photo`}
                alt={`Profilfoto von ${client.first_name} ${client.last_name}`}
              />
            )}
            <h2 id="client-title">
              {client.first_name} {client.last_name}
            </h2>
          </div>
          <NotesPanel clientId={client.id} canEdit={can(me, "record.notes.edit")} />

          <div className="akte-tabs" role="tablist" aria-label="Bereiche der Klientenakte">
            {TABS.map((t) => (
              <button
                key={t.id}
                type="button"
                role="tab"
                id={`akte-tab-${t.id}`}
                aria-selected={tab === t.id}
                aria-controls={`akte-panel-${t.id}`}
                className="akte-tab"
                onClick={() => setTab(t.id)}
              >
                {t.label}
              </button>
            ))}
          </div>

          <div role="tabpanel" id={`akte-panel-${tab}`} aria-labelledby={`akte-tab-${tab}`} className="akte-panel">
          {tab === "overview" && (
            <>
          <dl className="facts">
            <dt>Kundennummer</dt>
            <dd>{client.customer_number}</dd>
            {client.salutation && (
              <>
                <dt>Anrede</dt>
                <dd>{client.salutation}</dd>
              </>
            )}
            <dt>Geburtsdatum</dt>
            <dd>{formatDate(client.birth_date)}</dd>
            <dt>Geburtsort</dt>
            <dd>{client.birth_place ?? "–"}</dd>
            <dt>Anschrift</dt>
            <dd>{formatAddress(client) ?? "–"}</dd>
            <dt>Eintrittsdatum</dt>
            <dd>{formatDate(client.entry_date)}</dd>
            <dt>Vertragsbeginn</dt>
            <dd>{formatDate(client.contract_start)}</dd>
            <dt>Personalnummer</dt>
            <dd>{client.personnel_number ?? "–"}</dd>
            <dt>Fachbereich</dt>
            <dd>{client.department ?? "–"}</dd>
            <dt>Gruppen</dt>
            <dd>{client.groups.join(", ") || "–"}</dd>
            <dt>Bezugsbetreuung</dt>
            <dd>{client.assigned_staff.join(", ") || "–"}</dd>
          </dl>
          <PhonesSection
            clientId={client.id}
            canEdit={can(me, "record.phones.edit")}
            onMessage={can(me, "messages.send") ? () => onMessage(client.id) : undefined}
          />
          <ContactsSection clientId={client.id} canEdit={can(me, "record.contacts.assign")} />
            </>
          )}

          {tab === "files" && <DocumentsPanel
              clientId={client.id}
              canEdit={can(me, "record.documents.edit")}
              canArchive={can(me, "record.documents.archive")}
            />}
          {tab === "consents" && <ConsentsPanel clientId={client.id} canEdit={can(me, "record.consents.edit")} />}

          {tab === "docs" && (
            <>
          <div className="button-row">
            <button type="button" className="primary" onClick={() => onNewDoc(client.id)}>
              Neue Dokumentation für {client.first_name} {client.last_name}
            </button>
          </div>
          <div className="report-box">
            <h3>Verlaufsbericht (PDF)</h3>
            <p className="muted">
              Alle abgeschlossenen Dokumentationen zu {client.first_name} {client.last_name}, auf die
              Sie Zugriff haben – chronologisch. Ohne Datum: gesamter Zeitraum.
            </p>
            <div className="field-row">
              <div>
                <label htmlFor="rep-from">Von (optional)</label>
                <input id="rep-from" type="date" value={period.from} onChange={(e) => setPeriod({ ...period, from: e.target.value })} />
              </div>
              <div>
                <label htmlFor="rep-to">Bis (optional)</label>
                <input id="rep-to" type="date" value={period.to} onChange={(e) => setPeriod({ ...period, to: e.target.value })} />
              </div>
            </div>
            {period.from && period.to && period.from > period.to ? (
              <p className="error" role="alert">
                Das Startdatum liegt nach dem Enddatum.
              </p>
            ) : (
              <a className="button-link spaced" href={reportUrl} download>
                Verlaufsbericht herunterladen
              </a>
            )}
          </div>

          <h3>Dokumentationsverlauf</h3>
          {docs === null && <p role="status">Wird geladen …</p>}
          {docs?.length === 0 && <p className="muted">Noch keine Dokumentationen.</p>}
          <div className="doc-list" role="list">
            {docs?.map((d) => (
              <div role="listitem" key={d.id}>
                <DocCard doc={d} onOpen={onOpenDoc} />
              </div>
            ))}
          </div>
            </>
          )}
          </div>
        </>
      )}
    </section>
  );
}
