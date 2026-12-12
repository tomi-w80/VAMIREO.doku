import {
  ACK_SUMMARY_LABELS,
  DOC_STATUS_LABELS,
  DOC_TYPE_LABELS,
  formatDate,
  formatTimeRange,
  type DocSummary,
} from "../../api";

/** Kompakte Darstellung einer Dokumentation in Listen. */
export function DocCard({ doc, onOpen }: { doc: DocSummary; onOpen: (id: string) => void }) {
  const names = doc.participants.map((p) => p.name).join(", ");
  return (
    <button type="button" className="doc-card" onClick={() => onOpen(doc.id)}>
      <span className="doc-card-head">
        <span className={`status-badge status-badge--${doc.status}`}>
          {DOC_STATUS_LABELS[doc.status]}
        </span>
        <strong>{doc.title || DOC_TYPE_LABELS[doc.doc_type]}</strong>
        {doc.has_follow_up && <span className="status-badge status-badge--follow">Handlungsbedarf</span>}
        {doc.attachment_count > 0 && (
          <span className="muted small-text">
            {doc.attachment_count} {doc.attachment_count === 1 ? "Anhang" : "Anhänge"}
          </span>
        )}
      </span>
      <span className="doc-card-meta">
        {formatDate(doc.service_date)} {formatTimeRange(doc.start_time, doc.end_time)}
        {doc.category_name ? ` · ${doc.category_name}` : ""}
        {doc.author_name ? ` · ${doc.author_name}` : ""}
        {doc.backdated_days > 0 && ` · nachträglich erfasst (${doc.backdated_days} Tage)`}
      </span>
      <span className="doc-card-meta">
        {names || "–"}
        {doc.hidden_participants > 0 && ` + ${doc.hidden_participants} weitere`}
        {doc.ack && ` · ${ACK_SUMMARY_LABELS[doc.ack]}`}
      </span>
      {doc.excerpt && <span className="doc-card-excerpt">{doc.excerpt}</span>}
    </button>
  );
}
