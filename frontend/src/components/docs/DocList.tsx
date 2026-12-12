import { useEffect, useState } from "react";
import {
  api,
  ApiError,
  DOC_TYPE_LABELS,
  type ClientSummary,
  type DocSummary,
} from "../../api";
import { Section } from "../admin/common";
import { DocCard } from "./DocCard";

export type DocFilters = {
  q?: string;
  client_id?: string;
  doc_type?: string;
  status?: string;
  author?: string;
  date_from?: string;
  date_to?: string;
};

/** Dokumentationen suchen und filtern (DOK-009). Das Backend liefert nur Berechtigtes. */
export function DocList({
  initial,
  onOpen,
}: {
  initial?: DocFilters;
  onOpen: (id: string) => void;
}) {
  const [filters, setFilters] = useState<DocFilters>(initial ?? {});
  const [docs, setDocs] = useState<DocSummary[] | null>(null);
  const [clients, setClients] = useState<ClientSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<ClientSummary[]>("/clients?limit=500").then(setClients).catch(() => {});
  }, []);

  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(() => {
      const params = new URLSearchParams({ limit: "100" });
      for (const [key, value] of Object.entries(filters)) if (value) params.set(key, value);
      api<DocSummary[]>(`/documentations?${params}`)
        .then((data) => {
          if (!cancelled) {
            setDocs(data);
            setError(null);
          }
        })
        .catch((e) => !cancelled && setError(e instanceof ApiError ? e.message : "Fehler."));
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [filters]);

  const set = (key: keyof DocFilters, value: string) => setFilters({ ...filters, [key]: value });

  return (
    <Section id="doc-list" title="Dokumentationen">
      <div className="filter-grid">
        <div>
          <label htmlFor="df-q">Volltextsuche</label>
          <input id="df-q" type="search" value={filters.q ?? ""} onChange={(e) => set("q", e.target.value)} />
        </div>
        <div>
          <label htmlFor="df-client">Klient</label>
          <select id="df-client" value={filters.client_id ?? ""} onChange={(e) => set("client_id", e.target.value)}>
            <option value="">alle</option>
            {clients.map((c) => (
              <option key={c.id} value={c.id}>
                {c.last_name}, {c.first_name} ({c.customer_number})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="df-type">Art</label>
          <select id="df-type" value={filters.doc_type ?? ""} onChange={(e) => set("doc_type", e.target.value)}>
            <option value="">alle</option>
            {Object.entries(DOC_TYPE_LABELS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="df-status">Status</label>
          <select id="df-status" value={filters.status ?? ""} onChange={(e) => set("status", e.target.value)}>
            <option value="">alle</option>
            <option value="draft">Entwürfe (eigene)</option>
            <option value="finalized">Abgeschlossen (inkl. korrigiert)</option>
            <option value="corrected">Nur korrigierte</option>
          </select>
        </div>
        <div>
          <label htmlFor="df-from">Leistungsdatum von</label>
          <input id="df-from" type="date" value={filters.date_from ?? ""} onChange={(e) => set("date_from", e.target.value)} />
        </div>
        <div>
          <label htmlFor="df-to">bis</label>
          <input id="df-to" type="date" value={filters.date_to ?? ""} onChange={(e) => set("date_to", e.target.value)} />
        </div>
      </div>
      <label className="checkbox">
        <input
          type="checkbox"
          checked={filters.author === "me"}
          onChange={(e) => set("author", e.target.checked ? "me" : "")}
        />
        Nur von mir verfasste
      </label>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {docs === null && !error && <p role="status">Wird geladen …</p>}
      {docs?.length === 0 && <p className="muted">Keine Dokumentationen gefunden.</p>}
      <div className="doc-list" role="list">
        {docs?.map((d) => (
          <div role="listitem" key={d.id}>
            <DocCard doc={d} onOpen={onOpen} />
          </div>
        ))}
      </div>
    </Section>
  );
}
