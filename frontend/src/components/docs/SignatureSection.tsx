import { useState } from "react";
import {
  ACK_LABELS,
  api,
  DOC_TYPE_LABELS,
  formatDate,
  formatDateTime,
  type DocDetail,
} from "../../api";
import { Section, useSubmit } from "../admin/common";
import { SignaturePad, type PointerKind } from "./SignaturePad";

type Target = { kind: "client"; clientId: string; name: string } | { kind: "employee"; name: string };

const POINTER_LABELS: Record<string, string> = { touch: "Finger", pen: "Stift", mouse: "Maus" };

/** Unterschriften und Quittierungen einer abgeschlossenen Dokumentation (SIG-001 … SIG-005). */
export function SignatureSection({
  doc,
  meId,
  meName,
  onChanged,
}: {
  doc: DocDetail;
  meId: string;
  meName: string;
  onChanged: (doc: DocDetail) => void;
}) {
  const [target, setTarget] = useState<Target | null>(null);
  const action = useSubmit();
  const current = doc.signatures.filter((s) => s.current);
  const signedClient = new Map(current.filter((s) => s.client_id).map((s) => [s.client_id!, s]));
  const iSigned = current.some((s) => s.signer_user_id === meId);
  const subject = `${doc.title || DOC_TYPE_LABELS[doc.doc_type]} vom ${formatDate(doc.service_date)}, Fassung Version ${doc.version_no}`;

  const submit = (image: string, pointer: PointerKind) =>
    action.run(async () => {
      const body =
        target?.kind === "client"
          ? { signer_kind: "client", client_id: target.clientId, pointer_type: pointer, image }
          : { signer_kind: "employee", pointer_type: pointer, image };
      onChanged(await api<DocDetail>(`/documentations/${doc.id}/signatures`, { method: "POST", body }));
      setTarget(null);
    }, "Unterschrift gespeichert.");

  return (
    <Section id="dv-signatures" title="Unterschriften / Quittierung">
      <p className="muted">
        Elektronisch erfasste Unterschriften. Sie gelten für die jeweils unterschriebene Fassung;
        nach einer Unterschrift sind Änderungen nur noch als Nachtrag möglich.
      </p>

      {target ? (
        <SignaturePad
          label={`Unterschrift von ${target.name} – bestätigt: ${subject}`}
          busy={action.busy}
          onSubmit={submit}
          onCancel={() => setTarget(null)}
        />
      ) : (
        <>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Klient</th>
                  <th scope="col">Status</th>
                  <th scope="col">
                    <span className="sr-only">Aktion</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {doc.participants.map((p) => {
                  const sig = signedClient.get(p.client_id);
                  return (
                    <tr key={p.client_id}>
                      <td>{p.name}</td>
                      <td>
                        {sig
                          ? `unterschrieben am ${formatDateTime(sig.captured_at)}`
                          : ACK_LABELS[p.ack_status] === "–"
                            ? "nicht erforderlich"
                            : ACK_LABELS[p.ack_status]}
                      </td>
                      <td>
                        {!sig && doc.permissions.can_sign && (
                          <button
                            type="button"
                            className="small"
                            onClick={() => setTarget({ kind: "client", clientId: p.client_id, name: p.name })}
                          >
                            Unterschrift erfassen
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {doc.permissions.can_sign && !iSigned && (
            <button
              type="button"
              className="primary secondary"
              onClick={() => setTarget({ kind: "employee", name: meName })}
            >
              Selbst als Mitarbeiter/in unterschreiben
            </button>
          )}
        </>
      )}
      {action.feedback}

      {doc.signatures.length > 0 && (
        <>
          <h3>Erfasste Unterschriften</h3>
          <ul className="signature-list">
            {doc.signatures.map((s) => (
              <li key={s.id}>
                <img
                  src={`/api/documentations/${doc.id}/signatures/${s.id}/image`}
                  alt={`Unterschrift von ${s.signer_name}`}
                  className="sig-image"
                />
                <div>
                  <strong>{s.signer_name}</strong> ({s.signer_kind === "client" ? "Klient" : "Mitarbeiter/in"})
                  <br />
                  {formatDateTime(s.captured_at)} · erfasst von {s.captured_by_name ?? "–"} per{" "}
                  {POINTER_LABELS[s.pointer_type] ?? s.pointer_type}
                  <br />
                  <span className={s.current ? "" : "warning-inline"}>
                    gilt für Version {s.version_no}
                    {!s.current && " (ältere Fassung – danach geändert)"}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </Section>
  );
}
