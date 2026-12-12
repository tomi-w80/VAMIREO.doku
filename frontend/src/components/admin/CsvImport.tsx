import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  api,
  FIELD_LABELS,
  formatDateTime,
  formatValue,
  type ImportJob,
  type ImportJobDetail,
  type ImportRow,
} from "../../api";
import { Section, useSubmit } from "./common";

const STATUS_LABELS: Record<string, string> = {
  new: "Neu",
  changed: "Geändert",
  unchanged: "Unverändert",
  error: "Fehlerhaft",
};
const JOB_STATUS: Record<string, string> = {
  preview: "Vorschau – nicht ausgeführt",
  executed: "Ausgeführt",
  discarded: "Verworfen",
  expired: "Abgelaufen (Vorschaudaten gelöscht)",
};
const DELIMITER_LABELS: Record<string, string> = { ";": "Semikolon", ",": "Komma", "\t": "Tabulator" };
type Filter = "relevant" | "new" | "changed" | "error" | "warnings" | "all";

export function CsvImport() {
  const [job, setJob] = useState<ImportJobDetail | null>(null);
  const [jobs, setJobs] = useState<ImportJob[]>([]);
  const reloadJobs = useCallback(() => {
    api<ImportJob[]>("/admin/imports").then(setJobs).catch(() => {});
  }, []);
  useEffect(reloadJobs, [reloadJobs]);

  return (
    <>
      {job ? (
        <Preview
          job={job}
          onChange={(j) => {
            setJob(j);
            reloadJobs();
          }}
          onClose={() => setJob(null)}
        />
      ) : (
        <UploadForm
          onPreview={(j) => {
            setJob(j);
            reloadJobs();
          }}
        />
      )}
      <Section id="imp-history" title="Importprotokoll">
        {jobs.length === 0 && <p className="muted">Noch keine Importe.</p>}
        {jobs.length > 0 && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Hochgeladen</th>
                  <th scope="col">Von</th>
                  <th scope="col">Status</th>
                  <th scope="col">Ergebnis</th>
                  <th scope="col">
                    <span className="sr-only">Aktion</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((j) => {
                  const c = j.result_counts ?? j.preview_counts;
                  return (
                    <tr key={j.id}>
                      <td>{formatDateTime(j.created_at)}</td>
                      <td>{j.created_by_name ?? "–"}</td>
                      <td>{JOB_STATUS[j.status] ?? j.status}</td>
                      <td>
                        {c.new ?? 0} neu · {c.changed ?? 0} geändert · {c.unchanged ?? 0} unverändert
                        {(c.error ?? c.skipped_errors ?? 0) > 0 &&
                          ` · ${c.error ?? c.skipped_errors} fehlerhaft`}
                      </td>
                      <td>
                        <button
                          type="button"
                          className="small"
                          onClick={() =>
                            api<ImportJobDetail>(`/admin/imports/${j.id}`).then(setJob)
                          }
                        >
                          Details
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </>
  );
}

// ------------------------------------------------------------------ Hochladen

function UploadForm({ onPreview }: { onPreview: (job: ImportJobDetail) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [delimiter, setDelimiter] = useState("auto");
  const [dateFormat, setDateFormat] = useState("TT.MM.JJJJ");
  const [clearEmpty, setClearEmpty] = useState(false);
  const upload = useSubmit();

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) return;
    const data = new FormData();
    data.append("file", file);
    data.append("delimiter", delimiter);
    data.append("date_format", dateFormat);
    data.append("clear_empty", String(clearEmpty));
    await upload.run(async () => {
      onPreview(await api<ImportJobDetail>("/admin/imports", { method: "POST", form: data }));
    }, "Vorschau erstellt.");
  };

  return (
    <Section id="imp-upload" title="CSV-Stammdatenimport">
      <p>
        Erwartete Spalten: <code>Kundennummer, Vorname, Nachname, Geburtsdatum, Geburtsort,
        Eintrittsdatum</code>. Zusätzlich möglich: <code>Anrede, Straße, Hausnummer, PLZ, Ort,
        Ortsteil, Vertragsbeginn, Personalnummer</code> – fehlt eine dieser Spalten, bleibt das
        Feld unverändert. Die Kundennummer ist der Schlüssel: Bekannte Klienten werden
        aktualisiert, unbekannte neu angelegt. Es wird erst nach Ihrer Bestätigung etwas gespeichert.
      </p>
      <form className="form-grid" onSubmit={submit}>
        <label htmlFor="imp-file">CSV-Datei</label>
        <input
          id="imp-file"
          type="file"
          accept=".csv,text/csv,text/plain"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          required
        />
        <label htmlFor="imp-delim">Trennzeichen</label>
        <select id="imp-delim" value={delimiter} onChange={(e) => setDelimiter(e.target.value)}>
          <option value="auto">automatisch erkennen</option>
          <option value=";">Semikolon ( ; )</option>
          <option value=",">Komma ( , )</option>
          <option value="tab">Tabulator</option>
        </select>
        <label htmlFor="imp-date">Datumsformat in der Datei</label>
        <select id="imp-date" value={dateFormat} onChange={(e) => setDateFormat(e.target.value)}>
          <option value="TT.MM.JJJJ">TT.MM.JJJJ (z. B. 14.03.1985)</option>
          <option value="JJJJ-MM-TT">JJJJ-MM-TT (z. B. 1985-03-14)</option>
          <option value="TT/MM/JJJJ">TT/MM/JJJJ (z. B. 14/03/1985)</option>
        </select>
        <fieldset>
          <legend>Leere Felder in der Datei</legend>
          <label className="checkbox">
            <input type="radio" name="clear" checked={!clearEmpty} onChange={() => setClearEmpty(false)} />
            Vorhandene Werte behalten (empfohlen)
          </label>
          <label className="checkbox">
            <input type="radio" name="clear" checked={clearEmpty} onChange={() => setClearEmpty(true)} />
            Vorhandene Werte leeren (Geburtsdatum, Geburtsort, Eintrittsdatum)
          </label>
        </fieldset>
        <button type="submit" className="primary" disabled={upload.busy || !file}>
          {upload.busy ? "Datei wird geprüft …" : "Datei prüfen (Vorschau)"}
        </button>
      </form>
      {upload.message?.kind === "error" && upload.feedback}
    </Section>
  );
}

// ------------------------------------------------------------------ Vorschau / Ergebnis

function RowDetails({ row }: { row: ImportRow }) {
  return (
    <>
      {row.changes && (
        <ul className="compact">
          {Object.entries(row.changes).map(([f, [oldValue, newValue]]) => (
            <li key={f}>
              {FIELD_LABELS[f] ?? f}: <del>{formatValue(oldValue)}</del> → <ins>{formatValue(newValue)}</ins>
            </li>
          ))}
        </ul>
      )}
      {row.status === "new" && row.data && (
        <span>
          {[row.data.first_name, row.data.last_name].filter(Boolean).join(" ")}
          {row.data.birth_date ? `, geb. ${formatValue(row.data.birth_date)}` : ""}
        </span>
      )}
      {!row.changes && row.data === null && row.changed_fields.length > 0 && (
        <span className="muted">
          Felder: {row.changed_fields.map((f) => FIELD_LABELS[f] ?? f).join(", ")}
        </span>
      )}
      {row.errors.map((e) => (
        <div key={e} className="row-error">
          {e}
        </div>
      ))}
      {row.warnings.map((w) => (
        <div key={w} className="row-warning">
          {w}
        </div>
      ))}
    </>
  );
}

function Preview({
  job,
  onChange,
  onClose,
}: {
  job: ImportJobDetail;
  onChange: (job: ImportJobDetail) => void;
  onClose: () => void;
}) {
  const [filter, setFilter] = useState<Filter>("relevant");
  const [strategy, setStrategy] = useState<"all_or_nothing" | "valid_only">("all_or_nothing");
  const [confirmClear, setConfirmClear] = useState(false);
  const [checked, setChecked] = useState(false);
  const action = useSubmit();
  const counts = job.result_counts ?? job.preview_counts;
  const isPreview = job.status === "preview";
  const hasErrors = (job.preview_counts.error ?? 0) > 0;

  const rows = useMemo(
    () =>
      job.rows.filter((r) => {
        if (filter === "all") return true;
        if (filter === "relevant") return r.status !== "unchanged" || r.warnings.length > 0;
        if (filter === "warnings") return r.warnings.length > 0;
        return r.status === filter;
      }),
    [job.rows, filter],
  );

  const execute = () =>
    action.run(async () => {
      onChange(
        await api<ImportJobDetail>(`/admin/imports/${job.id}/execute`, {
          method: "POST",
          body: { strategy, confirm_clear: confirmClear },
        }),
      );
    }, "Import wurde ausgeführt.");

  const discard = () =>
    action.run(async () => {
      onChange(await api<ImportJobDetail>(`/admin/imports/${job.id}/discard`, { method: "POST" }));
    }, "Vorschau verworfen.");

  const canExecute =
    isPreview &&
    job.file_errors.length === 0 &&
    checked &&
    (!hasErrors || strategy === "valid_only") &&
    (!job.clear_empty || confirmClear);

  return (
    <Section
      id="imp-preview"
      title={isPreview ? "Vorschau prüfen" : `Import: ${JOB_STATUS[job.status]}`}
      actions={
        <button type="button" className="link" onClick={onClose}>
          ← Neue Datei
        </button>
      }
    >
      <p className="muted">
        Hochgeladen {formatDateTime(job.created_at)} von {job.created_by_name ?? "–"} ·{" "}
        {(job.size_bytes / 1024).toFixed(1)} KiB · {job.encoding} ·{" "}
        {DELIMITER_LABELS[job.delimiter] ?? job.delimiter} · {job.date_format}
        {job.clear_empty && " · Modus: leere Felder leeren"}
        <br />
        Prüfsumme (SHA-256): <code className="hash">{job.file_sha256}</code>
      </p>

      {job.file_errors.map((e) => (
        <p key={e} className="error" role="alert">
          {e}
        </p>
      ))}
      {job.file_warnings.map((w) => (
        <p key={w} className="warning">
          {w}
        </p>
      ))}

      <div className="tiles" role="list" aria-label="Zusammenfassung">
        <div className="tile tile-new" role="listitem">
          <span>{counts.new ?? 0}</span>neu
        </div>
        <div className="tile tile-changed" role="listitem">
          <span>{counts.changed ?? 0}</span>geändert
        </div>
        <div className="tile" role="listitem">
          <span>{counts.unchanged ?? 0}</span>unverändert
        </div>
        <div className="tile tile-error" role="listitem">
          <span>{counts.error ?? counts.skipped_errors ?? 0}</span>
          {isPreview ? "fehlerhaft" : "übersprungen"}
        </div>
        {isPreview && (
          <div className="tile tile-warning" role="listitem">
            <span>{counts.warnings ?? 0}</span>mit Hinweis
          </div>
        )}
      </div>
      {isPreview && (counts.duplicates ?? 0) > 0 && (
        <p className="muted">Davon {counts.duplicates} Zeilen mit doppelter Kundennummer.</p>
      )}

      {Object.keys(job.column_mapping).length > 0 && (
        <details>
          <summary>Spaltenzuordnung anzeigen</summary>
          <ul className="compact">
            {Object.entries(job.column_mapping).map(([col, target]) => (
              <li key={col}>
                „{col}“ → {target ? FIELD_LABELS[target] : <em>wird ignoriert</em>}
              </li>
            ))}
          </ul>
        </details>
      )}

      {job.rows.length > 0 && (
        <>
          <label htmlFor="imp-filter">Zeilen anzeigen</label>
          <select id="imp-filter" value={filter} onChange={(e) => setFilter(e.target.value as Filter)}>
            <option value="relevant">Neu, geändert, fehlerhaft oder mit Hinweis</option>
            <option value="new">Nur neue</option>
            <option value="changed">Nur geänderte</option>
            <option value="error">Nur fehlerhafte</option>
            <option value="warnings">Nur mit Hinweis</option>
            <option value="all">Alle</option>
          </select>
          {job.purged_at && (
            <p className="muted">
              Die Inhalte der Zeilen wurden nach Abschluss gelöscht; sichtbar bleiben Zeile,
              Kundennummer, Status und betroffene Felder.
            </p>
          )}
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Zeile</th>
                  <th scope="col">Kundennr.</th>
                  <th scope="col">Status</th>
                  <th scope="col">Details</th>
                </tr>
              </thead>
              <tbody>
                {rows.slice(0, 500).map((r) => (
                  <tr key={r.line} className={`row-${r.status}`}>
                    <td>{r.line}</td>
                    <td>{r.customer_number ?? "–"}</td>
                    <td>{STATUS_LABELS[r.status] ?? r.status}</td>
                    <td>
                      <RowDetails row={r} />
                    </td>
                  </tr>
                ))}
                {rows.length === 0 && (
                  <tr>
                    <td colSpan={4} className="muted">
                      Keine Zeilen für diesen Filter.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          {rows.length > 500 && <p className="muted">Es werden die ersten 500 von {rows.length} Zeilen angezeigt.</p>}
        </>
      )}

      {isPreview && job.file_errors.length === 0 && (
        <div className="confirm-box">
          <h3>Import ausführen</h3>
          {hasErrors && (
            <fieldset>
              <legend>Die Datei enthält fehlerhafte Zeilen</legend>
              <label className="checkbox">
                <input
                  type="radio"
                  name="strategy"
                  checked={strategy === "all_or_nothing"}
                  onChange={() => setStrategy("all_or_nothing")}
                />
                Nichts importieren – Datei zuerst korrigieren (empfohlen)
              </label>
              <label className="checkbox">
                <input
                  type="radio"
                  name="strategy"
                  checked={strategy === "valid_only"}
                  onChange={() => setStrategy("valid_only")}
                />
                Nur fehlerfreie Zeilen importieren, fehlerhafte überspringen
              </label>
            </fieldset>
          )}
          {job.clear_empty && (
            <label className="checkbox">
              <input
                type="checkbox"
                checked={confirmClear}
                onChange={(e) => setConfirmClear(e.target.checked)}
              />
              Ich bestätige, dass leere Felder vorhandene Werte löschen sollen.
            </label>
          )}
          <label className="checkbox">
            <input type="checkbox" checked={checked} onChange={(e) => setChecked(e.target.checked)} />
            Ich habe die Vorschau geprüft.
          </label>
          <div className="button-row">
            <button type="button" className="primary" disabled={!canExecute || action.busy} onClick={execute}>
              Import ausführen
            </button>
            <button type="button" className="small" disabled={action.busy} onClick={discard}>
              Vorschau verwerfen
            </button>
          </div>
        </div>
      )}
      {action.feedback}
    </Section>
  );
}
