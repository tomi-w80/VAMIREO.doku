"""Anwenderhandbuch als PDF – ohne Anmeldung abrufbar (Nr. 49)."""

from fastapi import APIRouter, Response

from app.auth.deps import DbSession
from app.files import organization as ORG
from app.handbook import render

router = APIRouter(tags=["Hilfe"])


@router.get("/handbook.pdf", summary="Handbuch (PDF, ohne Anmeldung)")
def handbook(db: DbSession) -> Response:
    """Immer passend zur installierten Version. Enthält keine personenbezogenen Daten – die
    Bildschirmfotos zeigen nur synthetische Demodaten. Das PDF wird je Tag zwischengespeichert,
    wiederholte Abrufe kosten daher kaum Rechenzeit."""
    content = render.render(ORG.get(db, ORG.ORG_NAME))
    return Response(
        content=content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'inline; filename="vamireo-handbuch.pdf"',
            "Cache-Control": "public, max-age=3600",
        },
    )
