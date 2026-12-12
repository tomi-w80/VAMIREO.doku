import { useEffect, useMemo, useState, type FormEvent } from "react";
import { appendDictation, Dictate } from "../Dictate";
import {
  api,
  ApiError,
  ATTENDANCE_LABELS,
  DOC_TYPE_LABELS,
  todayIso,
  CARE_FIELDS,
  type CareFieldKey,
  type Category,
  type Colleague,
  type ClientSummary,
  type DocDetail,
  type DocType,
  type MyGroup,
} from "../../api";
import { Section } from "../admin/common";
import { IconCare, IconGroup, IconMeasure, IconQuick } from "../Icons";

const TYPE_ICONS = { care: IconCare, group: IconGroup, measure: IconMeasure, quick: IconQuick };

export type EditorMode =
  | { kind: "new"; clientId?: string; docType?: DocType }
  | { kind: "edit"; doc: DocDetail }
  | { kind: "correct"; doc: DocDetail };

type Participant = { client_id: string; attendance: string | null };

type Form = {
  doc_type: DocType;
  service_date: string;
  start_time: string;
  end_time: string;
  category_id: string;
  group_id: string;
  title: string;
  content: string;
  responsible: string;
  materials: string;
  participants: Participant[];
  reason: string;
  goal: string;
  action_taken: string;
  outcome: string;
  follow_up: string;
  involved_persons: string;
  involved_staff: string[];
};

const EMPTY_CARE = {
  goal: "",
  action_taken: "",
  outcome: "",
  follow_up: "",
  involved_persons: "",
  involved_staff: [] as string[],
};

function initialForm(mode: EditorMode): Form {
  if (mode.kind === "new") {
    return {
      doc_type: mode.docType ?? "care",
      service_date: todayIso(),
      start_time: "",
      end_time: "",
      category_id: "",
      group_id: "",
      title: "",
      content: "",
      responsible: "",
      materials: "",
      participants: mode.clientId ? [{ client_id: mode.clientId, attendance: "present" }] : [],
      reason: "",
      ...EMPTY_CARE,
    };
  }
  const d = mode.doc;
  return {
    doc_type: d.doc_type,
    service_date: d.service_date,
    start_time: d.start_time?.slice(0, 5) ?? "",
    end_time: d.end_time?.slice(0, 5) ?? "",
    category_id: d.category_id ?? "",
    group_id: d.group_id ?? "",
    title: d.title ?? "",
    content: d.content,
    responsible: d.responsible ?? "",
    materials: d.materials ?? "",
    participants: d.participants.map((p) => ({ client_id: p.client_id, attendance: p.attendance })),
    reason: "",
    goal: d.goal ?? "",
    action_taken: d.action_taken ?? "",
    outcome: d.outcome ?? "",
    follow_up: d.follow_up ?? "",
    involved_persons: d.involved_persons ?? "",
    involved_staff: d.involved_staff.map((s) => s.user_id),
  };
}

const orNull = (v: string) => (v.trim() === "" ? null : v);

export function DocEditor({
  mode,
  onSaved,
  onCancel,
}: {
  mode: EditorMode;
  onSaved: (doc: DocDetail) => void;
  onCancel: () => void;
}) {
  const [form, setForm] = useState<Form>(() => initialForm(mode));
  const [dirty, setDirty] = useState(false);
  const [clients, setClients] = useState<ClientSummary[]>([]);
  const [groupClients, setGroupClients] = useState<Set<string> | null>(null);
  const [groups, setGroups] = useState<MyGroup[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [search, setSearch] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ text: string; conflict: boolean } | null>(null);

  const isCorrection = mode.kind === "correct";
  const isMeasure = form.doc_type === "measure";
  const isQuick = form.doc_type === "quick";
  const isCare = form.doc_type === "care";
  const [colleagues, setColleagues] = useState<Colleague[]>([]);
  const [staffSearch, setStaffSearch] = useState("");
  const existing = mode.kind === "new" ? null : mode.doc;
  // Zuletzt gespeicherter Entwurf (für erneutes Speichern mit aktueller lock_version)
  const [saved, setSaved] = useState<DocDetail | null>(mode.kind === "edit" ? mode.doc : null);

  useEffect(() => {
    api<ClientSummary[]>("/clients?limit=500").then(setClients).catch(() => {});
    api<MyGroup[]>("/me/groups").then(setGroups).catch(() => {});
    api<Category[]>("/doc-categories").then(setCategories).catch(() => {});
    api<Colleague[]>("/me/colleagues").then(setColleagues).catch(() => {});
  }, []);

  // Gruppe dient nur als Filter für die Auswahl – Teilnehmer werden nie automatisch übernommen (DOK-005)
  useEffect(() => {
    if (!form.group_id) {
      setGroupClients(null);
      return;
    }
    api<ClientSummary[]>(`/clients?limit=500&group_id=${encodeURIComponent(form.group_id)}`)
      .then((list) => setGroupClients(new Set(list.map((c) => c.id))))
      .catch(() => setGroupClients(null));
  }, [form.group_id]);

  useEffect(() => {
    if (!dirty) return;
    const warn = (e: BeforeUnloadEvent) => e.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const update = (patch: Partial<Form>) => {
    setForm((f) => ({ ...f, ...patch }));
    setDirty(true);
    setError(null);
  };

  const byId = useMemo(() => new Map(clients.map((c) => [c.id, c])), [clients]);
  const selectedIds = new Set(form.participants.map((p) => p.client_id));
  const candidates = clients.filter((c) => {
    if (selectedIds.has(c.id)) return false;
    if (groupClients && !groupClients.has(c.id)) return false;
    const term = search.trim().toLowerCase();
    return (
      !term ||
      `${c.first_name} ${c.last_name} ${c.customer_number}`.toLowerCase().includes(term)
    );
  });

  const addParticipant = (id: string) =>
    update({ participants: [...form.participants, { client_id: id, attendance: "present" }] });
  const removeParticipant = (id: string) =>
    update({ participants: form.participants.filter((p) => p.client_id !== id) });
  const setAttendance = (id: string, attendance: string) =>
    update({
      participants: form.participants.map((p) => (p.client_id === id ? { ...p, attendance } : p)),
    });

  const payload = () => ({
    service_date: form.service_date,
    start_time: orNull(form.start_time),
    end_time: orNull(form.end_time),
    category_id: orNull(form.category_id),
    group_id: orNull(form.group_id),
    title: orNull(form.title),
    content: form.content,
    responsible: isMeasure ? orNull(form.responsible) : null,
    materials: isMeasure ? orNull(form.materials) : null,
    ...(isCare
      ? {
          goal: orNull(form.goal),
          action_taken: orNull(form.action_taken),
          outcome: orNull(form.outcome),
          follow_up: orNull(form.follow_up),
          involved_persons: orNull(form.involved_persons),
          involved_staff: form.involved_staff,
        }
      : {}),
    participants: form.participants.map((p) => ({
      client_id: p.client_id,
      attendance: isMeasure ? p.attendance : null,
    })),
  });

  const save = async (finalize: boolean) => {
    if (finalize && !window.confirm(
      "Dokumentation jetzt abschließen? Danach sind Änderungen nur noch als protokollierte Korrektur oder Nachtrag möglich.",
    )) return;
    setBusy(true);
    setError(null);
    try {
      let doc: DocDetail;
      if (mode.kind === "correct") {
        doc = await api<DocDetail>(`/documentations/${mode.doc.id}/corrections`, {
          method: "POST",
          body: { ...payload(), lock_version: mode.doc.lock_version, reason: form.reason },
        });
      } else if (saved) {
        doc = await api<DocDetail>(`/documentations/${saved.id}`, {
          method: "PUT",
          body: { ...payload(), doc_type: form.doc_type, lock_version: saved.lock_version },
        });
      } else {
        doc = await api<DocDetail>("/documentations", {
          method: "POST",
          body: { ...payload(), doc_type: form.doc_type },
        });
      }
      if (finalize && mode.kind !== "correct") {
        try {
          doc = await api<DocDetail>(`/documentations/${doc.id}/finalize`, {
            method: "POST",
            body: { lock_version: doc.lock_version },
          });
        } catch (e) {
          // Entwurf ist gespeichert, Abschluss nicht möglich → im Editor bleiben und Grund zeigen
          setSaved(doc);
          setDirty(false);
          throw new ApiError(
            e instanceof ApiError ? e.status : 0,
            "Entwurf gespeichert, aber noch nicht abgeschlossen: " +
              (e instanceof ApiError ? e.message : "Fehler."),
          );
        }
      }
      setDirty(false);
      onSaved(doc);
    } catch (e) {
      setError({
        text: e instanceof ApiError ? e.message : "Speichern fehlgeschlagen.",
        conflict: e instanceof ApiError && e.status === 409,
      });
    } finally {
      setBusy(false);
    }
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    void save(false);
  };

  const cancel = () => {
    if (!dirty || window.confirm("Ungespeicherte Eingaben verwerfen?")) onCancel();
  };

  const title =
    mode.kind === "correct"
      ? "Korrektur erfassen"
      : mode.kind === "edit"
        ? "Entwurf bearbeiten"
        : "Neue Dokumentation";

  return (
    <Section
      id="doc-editor"
      title={title}
      actions={
        <button type="button" className="link" onClick={cancel}>
          Abbrechen
        </button>
      }
    >
      {isCorrection && (
        <p className="info">
          Die abgeschlossene Fassung bleibt unverändert erhalten. Die Korrektur wird als neue
          Version mit Begründung gespeichert.
        </p>
      )}
      <form className="form-grid" onSubmit={submit}>
        {!isCorrection && (
          <fieldset>
            <legend>Art der Dokumentation</legend>
            <div className="type-choices">
              {(Object.keys(DOC_TYPE_LABELS) as DocType[]).map((t) => {
                const Icon = TYPE_ICONS[t];
                return (
                  <label key={t} className={`type-choice tile--${t}`}>
                    <input
                      type="radio"
                      name="doc_type"
                      checked={form.doc_type === t}
                      onChange={() => update({ doc_type: t })}
                    />
                    <span className="tile-icon small-icon">
                      <Icon size={22} />
                    </span>
                    <span>
                      {DOC_TYPE_LABELS[t]}
                      {t === "quick" && <span className="muted block">kurzer Entwurf, später vervollständigen</span>}
                    </span>
                  </label>
                );
              })}
            </div>
          </fieldset>
        )}

        {(isMeasure || form.title) && (
          <>
            <label htmlFor="d-title">Titel{isMeasure ? "" : " (optional)"}</label>
            <input
              id="d-title"
              value={form.title}
              maxLength={200}
              placeholder={isMeasure ? "z. B. Belehrung Tischlerei" : ""}
              onChange={(e) => update({ title: e.target.value })}
            />
          </>
        )}

        <div className="field-row">
          <div>
            <label htmlFor="d-date">{isMeasure ? "Veranstaltungsdatum" : "Leistungsdatum"}</label>
            <input
              id="d-date"
              type="date"
              value={form.service_date}
              max={todayIso()}
              onChange={(e) => update({ service_date: e.target.value })}
              required
            />
          </div>
          <div>
            <label htmlFor="d-start">Beginn (optional)</label>
            <input id="d-start" type="time" value={form.start_time} onChange={(e) => update({ start_time: e.target.value })} />
          </div>
          <div>
            <label htmlFor="d-end">Ende (optional)</label>
            <input id="d-end" type="time" value={form.end_time} onChange={(e) => update({ end_time: e.target.value })} />
          </div>
        </div>
        {form.service_date < todayIso() && (
          <p className="warning">Das Datum liegt in der Vergangenheit – die Dokumentation wird als nachträglich erfasst gekennzeichnet.</p>
        )}

        {!isQuick && (
          <>
            <label htmlFor="d-cat">Kategorie</label>
            <select id="d-cat" value={form.category_id} onChange={(e) => update({ category_id: e.target.value })}>
              <option value="">– bitte wählen –</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
              {existing?.category_id && !categories.some((c) => c.id === existing.category_id) && (
                <option value={existing.category_id}>{existing.category_name ?? "bisherige Kategorie"}</option>
              )}
            </select>
          </>
        )}

        {(form.doc_type === "group" || isMeasure) && (
          <>
            <label htmlFor="d-group">Gruppe {isMeasure ? "" : "(optional)"}</label>
            <select id="d-group" value={form.group_id} onChange={(e) => update({ group_id: e.target.value })}>
              <option value="">– keine –</option>
              {groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
              {existing?.group_id && !groups.some((g) => g.id === existing.group_id) && (
                <option value={existing.group_id}>{existing.group_name ?? "bisherige Gruppe"}</option>
              )}
            </select>
          </>
        )}

        <fieldset className="participants">
          <legend>
            {isMeasure ? "Teilnehmer" : "Klient(en)"} – ausgewählt: {form.participants.length}
          </legend>
          {form.participants.length > 0 && (
            <ul className="selected-list">
              {form.participants.map((p) => {
                const c = byId.get(p.client_id);
                const label = c ? `${c.last_name}, ${c.first_name} (${c.customer_number})` : "Klient";
                return (
                  <li key={p.client_id}>
                    <span>{label}</span>
                    {isMeasure && (
                      <select
                        aria-label={`Teilnahme ${label}`}
                        value={p.attendance ?? "present"}
                        onChange={(e) => setAttendance(p.client_id, e.target.value)}
                      >
                        {Object.entries(ATTENDANCE_LABELS).map(([k, v]) => (
                          <option key={k} value={k}>
                            {v}
                          </option>
                        ))}
                      </select>
                    )}
                    <button type="button" className="small" onClick={() => removeParticipant(p.client_id)} aria-label={`${label} entfernen`}>
                      Entfernen
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
          <label htmlFor="d-search">
            Klient hinzufügen{groupClients ? " (aus der gewählten Gruppe)" : ""}
          </label>
          <input
            id="d-search"
            type="search"
            placeholder="Name oder Kundennummer"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <ul className="candidate-list">
            {candidates.slice(0, 30).map((c) => (
              <li key={c.id}>
                <button type="button" className="candidate" onClick={() => addParticipant(c.id)}>
                  + {c.last_name}, {c.first_name} <span className="muted">({c.customer_number})</span>
                </button>
              </li>
            ))}
            {candidates.length === 0 && <li className="muted">Keine weiteren Klienten verfügbar.</li>}
          </ul>
        </fieldset>

        {isCare && (
          <>
            {CARE_FIELDS.map((f) => (
              <div key={f.key} className="form-grid">
                <label htmlFor={`d-${f.key}`}>
                  {f.label}
                  <span className="field-hint" id={`d-${f.key}-hint`}>
                    {f.hint}
                  </span>
                </label>
                <textarea
                  id={`d-${f.key}`}
                  aria-describedby={`d-${f.key}-hint`}
                  rows={f.key === "goal" ? 2 : 4}
                  maxLength={20000}
                  value={form[f.key as CareFieldKey]}
                  onChange={(e) => update({ [f.key]: e.target.value } as Partial<Form>)}
                />
                <Dictate
                  field={f.label}
                  onText={(t) =>
                    update({
                      [f.key]: appendDictation(form[f.key as CareFieldKey], t, 20000),
                    } as Partial<Form>)
                  }
                />
              </div>
            ))}

            <fieldset className="participants">
              <legend>
                Beteiligte Mitarbeiter <span className="field-hint">bei gemeinsamer Betreuung</span>
              </legend>
              {form.involved_staff.length > 0 && (
                <ul className="selected-list">
                  {form.involved_staff.map((id) => {
                    const name = colleagues.find((c) => c.id === id)?.display_name ??
                      existing?.involved_staff.find((s) => s.user_id === id)?.name ?? "Mitarbeiter/in";
                    return (
                      <li key={id}>
                        <span>{name}</span>
                        <button
                          type="button"
                          className="small"
                          aria-label={`${name} entfernen`}
                          onClick={() => update({ involved_staff: form.involved_staff.filter((x) => x !== id) })}
                        >
                          Entfernen
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
              <label htmlFor="d-staff-search">Mitarbeiter/in hinzufügen</label>
              <input
                id="d-staff-search"
                type="search"
                placeholder="Name"
                value={staffSearch}
                onChange={(e) => setStaffSearch(e.target.value)}
              />
              <ul className="candidate-list short">
                {colleagues
                  .filter((c) => !form.involved_staff.includes(c.id))
                  .filter((c) => c.display_name.toLowerCase().includes(staffSearch.trim().toLowerCase()))
                  .slice(0, 20)
                  .map((c) => (
                    <li key={c.id}>
                      <button
                        type="button"
                        className="candidate"
                        onClick={() => update({ involved_staff: [...form.involved_staff, c.id] })}
                      >
                        + {c.display_name}
                      </button>
                    </li>
                  ))}
              </ul>
            </fieldset>

            <label htmlFor="d-persons">
              Beteiligte Personen
              <span className="field-hint">z. B. Angehörige, gesetzliche Betreuung, Ärztin</span>
            </label>
            <textarea
              id="d-persons"
              rows={2}
              maxLength={5000}
              value={form.involved_persons}
              onChange={(e) => update({ involved_persons: e.target.value })}
            />
          </>
        )}

        <label htmlFor="d-content">
          {isMeasure ? "Beschreibung" : isCare ? "Weitere Dokumentation / Verlauf (optional)" : "Dokumentationstext"}
        </label>
        <textarea
          id="d-content"
          rows={isQuick ? 4 : isCare ? 4 : 8}
          value={form.content}
          maxLength={20000}
          onChange={(e) => update({ content: e.target.value })}
        />
        <Dictate
          field="Dokumentationstext"
          onText={(t) => update({ content: appendDictation(form.content, t, 20000) })}
        />

        {isMeasure && (
          <>
            <label htmlFor="d-resp">Verantwortliche</label>
            <input id="d-resp" value={form.responsible} maxLength={300} onChange={(e) => update({ responsible: e.target.value })} />
            <label htmlFor="d-mat">Verwendete Unterlagen (Dateien folgen mit P4)</label>
            <textarea id="d-mat" rows={2} value={form.materials} onChange={(e) => update({ materials: e.target.value })} />
          </>
        )}

        {!isCorrection && (
          <p className="muted">
            Dateien (PDF, Word, Excel, Fotos) hängen Sie nach dem Speichern in der Ansicht der
            Dokumentation an.
          </p>
        )}

        {isCorrection && (
          <>
            <label htmlFor="d-reason">Begründung der Korrektur (Pflicht)</label>
            <input id="d-reason" value={form.reason} minLength={5} maxLength={1000} onChange={(e) => update({ reason: e.target.value })} required />
          </>
        )}

        {error && (
          <p className="error" role="alert">
            {error.text}
          </p>
        )}
        <div className="button-row sticky-actions">
          {isCorrection ? (
            <button type="submit" className="primary" disabled={busy}>
              Korrektur speichern
            </button>
          ) : (
            <>
              <button type="submit" className="primary secondary" disabled={busy}>
                {isQuick ? "Schnelldokumentation speichern" : "Entwurf speichern"}
              </button>
              {!isQuick && (
                <button type="button" className="primary" disabled={busy} onClick={() => save(true)}>
                  Speichern und abschließen
                </button>
              )}
            </>
          )}
        </div>
        {error?.conflict && (
          <p className="muted">
            Tipp: Kopieren Sie Ihren Text, brechen Sie ab und öffnen Sie die Dokumentation erneut.
          </p>
        )}
      </form>
    </Section>
  );
}
