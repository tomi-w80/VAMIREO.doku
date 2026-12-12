import { useCallback, useEffect, useState } from "react";
import { appendDictation, Dictate } from "../Dictate";
import {
  ACK_LABELS,
  ACK_SUMMARY_LABELS,
  api,
  ApiError,
  ATTENDANCE_LABELS,
  CARE_FIELDS,
  DOC_STATUS_LABELS,
  DOC_TYPE_LABELS,
  formatDate,
  formatDateTime,
  formatTimeRange,
  type DocDetail,
  type DocVersionDetail,
} from "../../api";
import { Section, useSubmit } from "../admin/common";
import { AttachmentSection } from "./AttachmentSection";
import { SignatureSection } from "./SignatureSection";

type Props = {
  id: string;
  meId: string;
  meName: string;
  onBack: () => void;
  onEdit: (doc: DocDetail) => void;
  onCorrect: (doc: DocDetail) => void;
  onDeleted: () => void;
};

export function DocView({ id, meId, meName, onBack, onEdit, onCorrect, onDeleted }: Props) {
  const [doc, setDoc] = useState<DocDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [openVersion, setOpenVersion] = useState<DocVersionDetail | null>(null);
  const [addendum, setAddendum] = useState("");
  const action = useSubmit();

  const load = useCallback(() => {
    api<DocDetail>(`/documentations/${encodeURIComponent(id)}`)
      .then(setDoc)
      .catch((e) =>
        setError(
          e instanceof ApiError && e.status === 404
            ? "Dokumentation nicht gefunden oder keine Berechtigung."
            : "Fehler beim Laden.",
        ),
      );
  }, [id]);
  useEffect(load, [load]);

  if (error)
    return (
      <Section id="dv" title="Dokumentation">
        <p className="error" role="alert">
          {error}
        </p>
        <button type="button" className="link" onClick={onBack}>
          ← Zurück
        </button>
      </Section>
    );
  if (!doc) return <p role="status">Wird geladen …</p>;

  const isDraft = doc.status === "draft";
  const isMeasure = doc.doc_type === "measure";
  const isCare = doc.doc_type === "care" || doc.doc_type === "quick";

  const finalize = () =>
    window.confirm(
      "Dokumentation jetzt abschließen? Danach sind Änderungen nur noch als protokollierte Korrektur oder Nachtrag möglich.",
    ) &&
    action.run(async () => {
      setDoc(
        await api<DocDetail>(`/documentations/${doc.id}/finalize`, {
          method: "POST",
          body: { lock_version: doc.lock_version },
        }),
      );
    }, "Dokumentation abgeschlossen.");

  const discard = () =>
    window.confirm("Entwurf endgültig verwerfen?") &&
    action.run(async () => {
      await api(`/documentations/${doc.id}`, { method: "DELETE" });
      onDeleted();
    }, "Entwurf verworfen.");

  const showVersion = async (no: number) => {
    if (openVersion?.version_no === no) return setOpenVersion(null);
    setOpenVersion(await api<DocVersionDetail>(`/documentations/${doc.id}/versions/${no}`));
  };

  return (
    <>
      <Section
        id="dv"
        title={doc.title || DOC_TYPE_LABELS[doc.doc_type]}
        actions={
          <div className="button-row tight">
            <a
              className="button-link"
              href={`/api/documentations/${doc.id}/pdf`}
              download
              aria-label="Dokumentation als PDF herunterladen"
            >
              PDF herunterladen
            </a>
            <button type="button" className="link" onClick={onBack}>
              ← Zurück
            </button>
          </div>
        }
      >
        <p>
          <span className={`status-badge status-badge--${doc.status}`}>{DOC_STATUS_LABELS[doc.status]}</span>{" "}
          {DOC_TYPE_LABELS[doc.doc_type]}
          {doc.version_no > 0 && ` · Version ${doc.version_no}`}
        </p>
        {doc.backdated_days > 0 && (
          <p className="warning">
            Nachträglich erfasst: Leistungsdatum {formatDate(doc.service_date)}, erfasst am{" "}
            {formatDateTime(doc.created_at)} ({doc.backdated_days} Tage später).
          </p>
        )}
        <dl className="facts">
          <dt>{isMeasure ? "Veranstaltung" : "Leistungsdatum"}</dt>
          <dd>
            {formatDate(doc.service_date)} {formatTimeRange(doc.start_time, doc.end_time)}
          </dd>
          <dt>Kategorie</dt>
          <dd>{doc.category_name ?? "–"}</dd>
          {doc.group_name && (
            <>
              <dt>Gruppe</dt>
              <dd>{doc.group_name}</dd>
            </>
          )}
          {doc.involved_staff.length > 0 && (
            <>
              <dt>Beteiligte Mitarbeiter</dt>
              <dd>{doc.involved_staff.map((s) => s.name).join(", ")}</dd>
            </>
          )}
          {doc.involved_persons && (
            <>
              <dt>Beteiligte Personen</dt>
              <dd className="pre">{doc.involved_persons}</dd>
            </>
          )}
          <dt>Verfasst von</dt>
          <dd>{doc.author_name ?? "–"}</dd>
          <dt>Erfasst am</dt>
          <dd>{formatDateTime(doc.created_at)}</dd>
          {doc.finalized_at && (
            <>
              <dt>Abgeschlossen am</dt>
              <dd>{formatDateTime(doc.finalized_at)}</dd>
            </>
          )}
          {isMeasure && (
            <>
              <dt>Verantwortliche</dt>
              <dd>{doc.responsible ?? "–"}</dd>
              <dt>Unterlagen</dt>
              <dd className="pre">{doc.materials ?? "–"}</dd>
            </>
          )}
        </dl>

        <h3>{isMeasure ? "Teilnehmer" : "Klient(en)"}</h3>
        {isMeasure ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Name</th>
                  <th scope="col">Kundennr.</th>
                  <th scope="col">Teilnahme</th>
                  <th scope="col">Quittierung</th>
                </tr>
              </thead>
              <tbody>
                {doc.participants.map((p) => (
                  <tr key={p.client_id}>
                    <td>{p.name}</td>
                    <td>{p.customer_number}</td>
                    <td>{p.attendance ? ATTENDANCE_LABELS[p.attendance] : "–"}</td>
                    <td>{ACK_LABELS[p.ack_status]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <ul className="plain">
            {doc.participants.map((p) => (
              <li key={p.client_id}>
                {p.name} <span className="muted">({p.customer_number})</span>
              </li>
            ))}
          </ul>
        )}
        {doc.hidden_participants > 0 && (
          <p className="muted">
            + {doc.hidden_participants} weitere Teilnehmende, für die Sie keine Berechtigung haben.
          </p>
        )}
        {doc.ack && <p className="muted">{ACK_SUMMARY_LABELS[doc.ack]}</p>}

        {isCare &&
          CARE_FIELDS.filter((f) => doc[f.key]).map((f) => (
            <div key={f.key} className={f.key === "follow_up" ? "care-block care-block--follow" : "care-block"}>
              <h3>{f.label}</h3>
              <div className="doc-content">{doc[f.key]}</div>
            </div>
          ))}
        {(!isCare || doc.content) && (
          <>
            <h3>{isMeasure ? "Beschreibung" : isCare ? "Weitere Dokumentation" : "Dokumentation"}</h3>
            <div className="doc-content">{doc.content || <span className="muted">(noch kein Text)</span>}</div>
          </>
        )}

        <div className="button-row">
          {doc.permissions.can_edit && (
            <>
              <button type="button" className="primary secondary" onClick={() => onEdit(doc)}>
                {doc.doc_type === "quick" ? "Vervollständigen" : "Bearbeiten"}
              </button>
              {doc.doc_type !== "quick" && (
                <button type="button" className="primary" disabled={action.busy} onClick={finalize}>
                  Abschließen
                </button>
              )}
              <button type="button" className="small" disabled={action.busy} onClick={discard}>
                Entwurf verwerfen
              </button>
            </>
          )}
          {doc.permissions.signed && (
            <p className="muted">
              Diese Fassung ist unterschrieben – Änderungen sind nur noch als Nachtrag möglich.
            </p>
          )}
          {doc.permissions.can_correct && (
            <button type="button" className="primary secondary" onClick={() => onCorrect(doc)}>
              Korrigieren (neue Version)
            </button>
          )}
        </div>
        {action.feedback}
      </Section>

      <AttachmentSection doc={doc} onChanged={setDoc} />

      {!isDraft && (
        <SignatureSection doc={doc} meId={meId} meName={meName} onChanged={setDoc} />
      )}

      {!isDraft && (
        <Section id="dv-addenda" title="Nachträge">
          {doc.addenda.length === 0 && <p className="muted">Keine Nachträge.</p>}
          <ol className="history">
            {doc.addenda.map((a) => (
              <li key={a.id}>
                <div className="history-head">
                  <strong>{formatDateTime(a.created_at)}</strong> · {a.author_name ?? "–"}
                </div>
                <div className="pre">{a.text}</div>
              </li>
            ))}
          </ol>
          {doc.permissions.can_addendum && (
            <form
              className="form-grid"
              onSubmit={async (e) => {
                e.preventDefault();
                const ok = await action.run(async () => {
                  setDoc(
                    await api<DocDetail>(`/documentations/${doc.id}/addenda`, {
                      method: "POST",
                      body: { text: addendum },
                    }),
                  );
                }, "Nachtrag gespeichert.");
                if (ok) setAddendum("");
              }}
            >
              <label htmlFor="dv-add">Nachtrag hinzufügen (der ursprüngliche Text bleibt unverändert)</label>
              <textarea id="dv-add" rows={3} value={addendum} maxLength={5000} onChange={(e) => setAddendum(e.target.value)} required />
              <Dictate field="Nachtrag" onText={(t) => setAddendum((a) => appendDictation(a, t, 5000))} />
              <button type="submit" className="primary" disabled={action.busy}>
                Nachtrag speichern
              </button>
            </form>
          )}
        </Section>
      )}

      {doc.versions.length > 0 && (
        <Section id="dv-versions" title="Versionen">
          <ol className="history">
            {doc.versions.map((v) => (
              <li key={v.version_no}>
                <div className="history-head">
                  <strong>Version {v.version_no}</strong> · {v.kind === "final" ? "Abschluss" : "Korrektur"} ·{" "}
                  {formatDateTime(v.created_at)} · {v.created_by_name ?? "–"}
                </div>
                {v.reason && <div>Begründung: {v.reason}</div>}
                <div className="muted hash">Prüfsumme: {v.content_hash}</div>
                <button type="button" className="small spaced" onClick={() => showVersion(v.version_no)}>
                  {openVersion?.version_no === v.version_no ? "Fassung ausblenden" : "Fassung anzeigen"}
                </button>
                {openVersion?.version_no === v.version_no && (
                  <div className="version-box">
                    <p className="muted">
                      {formatDate(openVersion.snapshot.service_date)} ·{" "}
                      {openVersion.snapshot.category?.name ?? "–"} ·{" "}
                      {openVersion.snapshot.participants.map((p) => p.name).join(", ")}
                      {openVersion.hidden_participants > 0 && ` + ${openVersion.hidden_participants} weitere`}
                    </p>
                    {openVersion.snapshot.title && <strong>{openVersion.snapshot.title}</strong>}
                    <div className="doc-content">{openVersion.snapshot.content}</div>
                  </div>
                )}
              </li>
            ))}
          </ol>
        </Section>
      )}
    </>
  );
}
