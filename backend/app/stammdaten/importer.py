"""CSV-Stammdatenabgleich: Vorschau → Bestätigung → Ausführung (CSV-003 … CSV-008).

Ablauf
1. `create_preview` liest die Datei, prüft jede Zeile und vergleicht sie mit dem aktuellen Bestand.
   Die Rohdatei wird NICHT gespeichert – nur Prüfsumme, Metadaten und die geprüften Zeilen.
2. `execute` vergleicht in einer Transaktion erneut mit dem dann aktuellen Bestand
   (Änderungen zwischen Vorschau und Bestätigung werden berücksichtigt) und schreibt nur
   tatsächlich geänderte, importverwaltete Felder.
3. Danach (oder beim Verwerfen bzw. nach Fristablauf) werden die personenbezogenen Zeilendaten
   gelöscht. Dauerhaft bleiben Zähler, Zeilennummern, Kundennummern, Feldnamen und Meldungen.
"""

import hashlib
import uuid
from collections import defaultdict
from datetime import timedelta
from typing import Literal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app import audit
from app.core.config import get_settings
from app.models import Client, CsvImportJob, CsvImportRow, User, as_utc, utcnow
from app.stammdaten import fields as F
from app.stammdaten.csv_parser import LABELS, parse_csv

Strategy = Literal["all_or_nothing", "valid_only"]


class ImportConflict(Exception):
    """Ausführung nicht möglich – Meldung ist für Benutzer gedacht."""


def _chunks(items: list[str], size: int = 1000):
    for i in range(0, len(items), size):
        yield items[i : i + size]


def _load_clients(db: Session, numbers: list[str], *, lock: bool = False) -> dict[str, Client]:
    found: dict[str, Client] = {}
    for chunk in _chunks(numbers):
        stmt = select(Client).where(Client.customer_number.in_(chunk))
        if lock and db.bind is not None and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update()
        for client in db.execute(stmt).scalars():
            found[client.customer_number] = client
    return found


def _leading_zero_index(db: Session) -> dict[str, list[str]]:
    """Kundennummern ohne führende Nullen → vorhandene Schreibweisen.
    Erkennt z. B. „815“ aus Excel, wenn „0815“ bereits existiert (CSV-002)."""
    index: dict[str, list[str]] = defaultdict(list)
    for (number,) in db.execute(select(Client.customer_number)):
        index[number.lstrip("0") or "0"].append(number)
    return index


def purge_job(db: Session, job: CsvImportJob) -> None:
    db.execute(
        update(CsvImportRow).where(CsvImportRow.job_id == job.id).values(data=None, changes=None)
    )
    job.purged_at = utcnow()


def purge_expired(db: Session) -> int:
    """Nicht ausgeführte Vorschauen nach Fristablauf verwerfen und Daten löschen (CSV-008)."""
    limit = utcnow() - timedelta(hours=get_settings().import_staging_hours)
    jobs = (
        db.execute(
            select(CsvImportJob).where(
                CsvImportJob.status == "preview", CsvImportJob.created_at < limit
            )
        )
        .scalars()
        .all()
    )
    for job in jobs:
        job.status = "expired"
        purge_job(db, job)
    return len(jobs)


def create_preview(
    db: Session,
    actor: User,
    content: bytes,
    *,
    delimiter: str | None,
    date_format: str,
    clear_empty: bool,
) -> CsvImportJob:
    settings = get_settings()
    purge_expired(db)
    checksum = hashlib.sha256(content).hexdigest()
    parsed = parse_csv(
        content, delimiter=delimiter, date_format=date_format, max_rows=settings.import_max_rows
    )

    job = CsvImportJob(
        id=uuid.uuid4(),
        created_by=actor.id,
        file_sha256=checksum,
        size_bytes=len(content),
        encoding=parsed.encoding,
        delimiter=parsed.delimiter,
        date_format=date_format,
        clear_empty=clear_empty,
        status="preview",
        column_mapping=parsed.column_mapping,
        file_errors=list(parsed.file_errors),
        file_warnings=list(parsed.file_warnings),
        preview_counts={},
    )

    previous = db.execute(
        select(CsvImportJob.executed_at)
        .where(CsvImportJob.file_sha256 == checksum, CsvImportJob.status == "executed")
        .order_by(CsvImportJob.executed_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    if previous:
        job.file_warnings.append(
            "Eine Datei mit identischem Inhalt wurde bereits am "
            f"{as_utc(previous).strftime('%d.%m.%Y')} importiert."
        )
    db.add(job)

    counts = {"new": 0, "changed": 0, "unchanged": 0, "error": 0, "duplicates": 0, "warnings": 0}
    if not parsed.file_errors:
        numbers = [r.customer_number for r in parsed.rows if r.customer_number]
        existing = _load_clients(db, numbers)
        zero_index = _leading_zero_index(db)

        for row in parsed.rows:
            client = existing.get(row.customer_number) if row.customer_number else None
            changes: F.Changes = {}
            if not row.errors:
                if client is None:
                    missing = [LABELS[f] for f in F.REQUIRED_FOR_NEW if not row.values.get(f)]
                    if missing:
                        row.errors.append(
                            "Für eine Neuanlage fehlen Pflichtfelder: " + ", ".join(missing) + "."
                        )
                    similar = [
                        n
                        for n in zero_index.get(row.customer_number.lstrip("0") or "0", [])
                        if n != row.customer_number
                    ]
                    if similar:
                        row.warnings.append(
                            "Ähnliche Kundennummer existiert bereits ("
                            + ", ".join(similar)
                            + ") – wurden führende Nullen entfernt, z. B. durch Excel?"
                        )
                else:
                    if clear_empty and any(row.values.get(f) is None for f in F.REQUIRED_FOR_NEW):
                        row.errors.append("Vorname und Nachname dürfen nicht geleert werden.")
                    changes = F.compute_changes(client, row.values, clear_empty=clear_empty)
                    if not client.is_active:
                        row.warnings.append("Klient ist archiviert; Archivierung bleibt bestehen.")

            if row.errors:
                status = "error"
                if any("Dublette" in e for e in row.errors):
                    counts["duplicates"] += 1
            elif client is None:
                status = "new"
            else:
                status = "changed" if changes else "unchanged"
            counts[status] += 1
            if row.warnings:
                counts["warnings"] += 1

            db.add(
                CsvImportRow(
                    job_id=job.id,
                    line=row.line,
                    customer_number=row.customer_number,
                    status=status,
                    data=F.serialize_values(row.values) if row.values else None,
                    changes=F.serialize_changes(changes) if changes else None,
                    changed_fields=sorted(changes),
                    errors=row.errors,
                    warnings=row.warnings,
                    client_id=client.id if client else None,
                )
            )
    job.preview_counts = counts
    audit.record(
        db,
        "import.previewed",
        actor_id=actor.id,
        entity="csv_import",
        entity_id=job.id,
        details={"counts": counts, "file_errors": len(job.file_errors), "sha256": checksum},
    )
    db.commit()
    return job


def _require_open(db: Session, job: CsvImportJob) -> None:
    if job.status != "preview":
        raise ImportConflict("Dieser Import ist bereits abgeschlossen oder verworfen.")
    limit = timedelta(hours=get_settings().import_staging_hours)
    if utcnow() - as_utc(job.created_at) > limit:
        job.status = "expired"
        purge_job(db, job)
        db.commit()
        raise ImportConflict("Die Vorschau ist abgelaufen. Bitte die Datei erneut hochladen.")


def execute(
    db: Session, actor: User, job: CsvImportJob, *, strategy: Strategy, confirm_clear: bool
) -> CsvImportJob:
    _require_open(db, job)
    if job.file_errors:
        raise ImportConflict(
            "Die Datei enthält grundlegende Fehler und kann nicht importiert werden."
        )
    error_count = job.preview_counts.get("error", 0)
    if error_count and strategy != "valid_only":
        raise ImportConflict(
            f"Die Datei enthält {error_count} fehlerhafte Zeile(n). Entweder die Datei korrigieren "
            "oder ausdrücklich „nur fehlerfreie Zeilen importieren“ wählen."
        )
    if job.clear_empty and not confirm_clear:
        raise ImportConflict("Der Modus „leere Felder leeren“ muss gesondert bestätigt werden.")

    rows = (
        db.execute(
            select(CsvImportRow)
            .where(CsvImportRow.job_id == job.id, CsvImportRow.status != "error")
            .order_by(CsvImportRow.line)
        )
        .scalars()
        .all()
    )
    existing = _load_clients(db, [r.customer_number for r in rows if r.customer_number], lock=True)

    result = {"new": 0, "changed": 0, "unchanged": 0, "skipped_errors": error_count}
    for row in rows:
        values = F.deserialize_values(row.data or {})
        client = existing.get(row.customer_number)
        if client is None:
            client = F.create_client(
                db,
                row.customer_number,
                values,
                actor_id=actor.id,
                source="import",
                import_job_id=job.id,
            )
            existing[row.customer_number] = client
            row.status, row.changed_fields = "new", sorted(k for k, v in values.items() if v)
            audit.record(
                db,
                "client.created",
                actor_id=actor.id,
                entity="client",
                entity_id=client.id,
                details={"via": "import", "job": str(job.id)},
            )
        else:
            changes = F.compute_changes(client, values, clear_empty=job.clear_empty)
            if changes:
                F.apply_changes(
                    db, client, changes, actor_id=actor.id, source="import", import_job_id=job.id
                )
                audit.record(
                    db,
                    "client.updated",
                    actor_id=actor.id,
                    entity="client",
                    entity_id=client.id,
                    details={"via": "import", "job": str(job.id), "fields": sorted(changes)},
                )
                row.status = "changed"
            else:
                row.status = "unchanged"
            row.changed_fields = sorted(changes)
        row.client_id = client.id
        result[row.status] += 1

    job.status = "executed"
    job.strategy = strategy
    job.result_counts = result
    job.executed_at = utcnow()
    job.executed_by = actor.id
    purge_job(db, job)
    audit.record(
        db,
        "import.executed",
        actor_id=actor.id,
        entity="csv_import",
        entity_id=job.id,
        details={"counts": result, "strategy": strategy},
    )
    db.commit()
    return job


def discard(db: Session, actor: User, job: CsvImportJob) -> CsvImportJob:
    _require_open(db, job)
    job.status = "discarded"
    purge_job(db, job)
    audit.record(db, "import.discarded", actor_id=actor.id, entity="csv_import", entity_id=job.id)
    db.commit()
    return job
