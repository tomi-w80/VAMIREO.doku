"""CSV-Stammdatenimport (CSV-001 … CSV-009). Nur Organisationsadministration."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.api.admin_clients import read_upload
from app.auth.deps import DbSession
from app.core.config import get_settings
from app.models import CsvImportJob, CsvImportRow, User
from app.permissions import Perm
from app.stammdaten import importer
from app.stammdaten.csv_parser import DATE_FORMATS

ClientsCsv = Perm("clients.csv")

router = APIRouter(prefix="/admin/imports", tags=["Verwaltung – CSV-Import"])


class ImportRowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    line: int
    customer_number: str | None
    status: str
    data: dict[str, Any] | None
    changes: dict[str, Any] | None
    changed_fields: list[str]
    errors: list[str]
    warnings: list[str]


class ImportJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    created_by_name: str | None = None
    file_sha256: str
    size_bytes: int
    encoding: str
    delimiter: str
    date_format: str
    clear_empty: bool
    status: str
    strategy: str | None
    preview_counts: dict[str, int]
    result_counts: dict[str, int] | None
    executed_at: datetime | None
    purged_at: datetime | None


class ImportJobDetail(ImportJobOut):
    column_mapping: dict[str, str]
    file_errors: list[str]
    file_warnings: list[str]
    rows: list[ImportRowOut] = []


class ExecuteIn(BaseModel):
    strategy: Literal["all_or_nothing", "valid_only"] = "all_or_nothing"
    confirm_clear: bool = False


def _get_job(db: DbSession, job_id: uuid.UUID) -> CsvImportJob:
    job = db.get(CsvImportJob, job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Nicht gefunden.")
    return job


def _detail(db: DbSession, job: CsvImportJob) -> ImportJobDetail:
    out = ImportJobDetail.model_validate(job)
    out.created_by_name = db.execute(
        select(User.display_name).where(User.id == job.created_by)
    ).scalar_one_or_none()
    rows = db.execute(
        select(CsvImportRow).where(CsvImportRow.job_id == job.id).order_by(CsvImportRow.line)
    ).scalars()
    out.rows = [ImportRowOut.model_validate(r) for r in rows]
    return out


@router.post(
    "", response_model=ImportJobDetail, status_code=201, summary="CSV hochladen → Vorschau"
)
def upload(
    actor: ClientsCsv,
    db: DbSession,
    file: Annotated[UploadFile, File(description="CSV-Datei")],
    delimiter: Annotated[Literal["auto", ";", ",", "tab"], Form()] = "auto",
    date_format: Annotated[str, Form()] = "TT.MM.JJJJ",
    clear_empty: Annotated[bool, Form()] = False,
) -> ImportJobDetail:
    if date_format not in DATE_FORMATS:
        raise HTTPException(422, detail="Unbekanntes Datumsformat.")
    content = read_upload(file, get_settings().import_max_bytes, "Die Datei")
    if not content:
        raise HTTPException(422, detail="Die Datei ist leer.")
    sep = {"auto": None, "tab": "\t"}.get(delimiter, delimiter)
    job = importer.create_preview(
        db, actor, content, delimiter=sep, date_format=date_format, clear_empty=clear_empty
    )
    return _detail(db, job)


@router.get("", response_model=list[ImportJobOut], summary="Importprotokoll")
def list_jobs(_: ClientsCsv, db: DbSession) -> list[ImportJobOut]:
    if importer.purge_expired(db):
        db.commit()
    rows = db.execute(
        select(CsvImportJob, User.display_name)
        .outerjoin(User, User.id == CsvImportJob.created_by)
        .order_by(CsvImportJob.created_at.desc())
        .limit(100)
    ).all()
    result = []
    for job, name in rows:
        out = ImportJobOut.model_validate(job)
        out.created_by_name = name
        result.append(out)
    return result


@router.get("/{job_id}", response_model=ImportJobDetail, summary="Import mit Zeilen")
def get_job(job_id: uuid.UUID, _: ClientsCsv, db: DbSession) -> ImportJobDetail:
    return _detail(db, _get_job(db, job_id))


@router.post("/{job_id}/execute", response_model=ImportJobDetail, summary="Import ausführen")
def execute(
    job_id: uuid.UUID, body: ExecuteIn, actor: ClientsCsv, db: DbSession
) -> ImportJobDetail:
    job = _get_job(db, job_id)
    try:
        importer.execute(db, actor, job, strategy=body.strategy, confirm_clear=body.confirm_clear)
    except importer.ImportConflict as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from None
    return _detail(db, job)


@router.post("/{job_id}/discard", response_model=ImportJobDetail, summary="Vorschau verwerfen")
def discard(job_id: uuid.UUID, actor: ClientsCsv, db: DbSession) -> ImportJobDetail:
    job = _get_job(db, job_id)
    try:
        importer.discard(db, actor, job)
    except importer.ImportConflict as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from None
    return _detail(db, job)
