"""Berichte je Klient: Verlaufsbericht als PDF (DAT-004, DAT-005)."""

import uuid
from datetime import date

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import exists, select

from app import audit
from app.api import clients as client_api
from app.api import documentations as doc_api
from app.auth.deps import CurrentUser, DbSession
from app.documentation import service as S
from app.files import organization as ORG
from app.models import DocStatus, Documentation, DocumentationParticipant, utcnow
from app.reports import pdf as PDF

router = APIRouter(prefix="/clients", tags=["Berichte"])

MAX_ENTRIES = 1000


@router.get("/{client_id}/report.pdf", summary="Verlaufsbericht des Klienten als PDF")
def client_report(
    client_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    date_from: date | None = None,
    date_to: date | None = None,
) -> Response:
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, detail="Das Startdatum liegt nach dem Enddatum.")
    # gleiche Zugriffsprüfung wie die Klientenansicht (AUTH-010); sonst 404
    client = client_api.get_client(client_id, user, db)

    stmt = select(Documentation).where(
        S.visible_docs_condition(user),
        Documentation.status.in_([DocStatus.FINAL, DocStatus.CORRECTED]),
        exists().where(
            DocumentationParticipant.documentation_id == Documentation.id,
            DocumentationParticipant.client_id == client_id,
        ),
    )
    if date_from:
        stmt = stmt.where(Documentation.service_date >= date_from)
    if date_to:
        stmt = stmt.where(Documentation.service_date <= date_to)
    docs = (
        db.execute(
            stmt.order_by(Documentation.service_date, Documentation.created_at).limit(
                MAX_ENTRIES + 1
            )
        )
        .scalars()
        .all()
    )
    if len(docs) > MAX_ENTRIES:
        raise HTTPException(
            422, detail=f"Mehr als {MAX_ENTRIES} Einträge – bitte Zeitraum eingrenzen."
        )
    details = [doc_api._detail(db, user, d) for d in docs]

    logo = ORG.logo_path()
    context = PDF.ReportContext(
        org_name=ORG.get(db, ORG.ORG_NAME),
        org_logo=logo if ORG.get(db, ORG.ORG_LOGO) and logo.is_file() else None,
        generated_by=user.display_name,
        generated_at=utcnow(),
        signature_images={},
    )
    info = PDF.ClientInfo(
        id=str(client.id),
        name=f"{client.first_name} {client.last_name}",
        customer_number=client.customer_number,
        birth_date=client.birth_date,
        department=client.department,
        groups=client.groups,
    )
    content = PDF.render_client_report(info, details, context, date_from, date_to)
    audit.record(
        db,
        "client.report_exported",
        actor_id=user.id,
        entity="client",
        entity_id=client.id,
        details={
            "entries": len(details),
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
        },
    )
    db.commit()
    filename = f"verlaufsbericht_{client.customer_number}_{utcnow():%Y%m%d}.pdf"
    return Response(
        content=content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "private, no-store",
        },
    )
