"""Regeln für Klientenstammdaten: Abgleich und Änderungsverlauf (KL-001, CSV-003, CSV-007)."""

import uuid
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.models import Client, ClientHistory

# Felder, die der CSV-Import verwaltet (CSV-001). Alles andere (Fachbereich, Foto, Gruppen,
# Zuordnungen, Dokumentationen …) fasst der Import niemals an (CSV-003).
IMPORT_FIELDS: tuple[str, ...] = (
    "first_name",
    "last_name",
    "birth_date",
    "birth_place",
    "entry_date",
    "salutation",
    "street",
    "house_number",
    "postal_code",
    "city",
    "district",
    "contract_start",
    "personnel_number",
)
#: Erweiterter Klientenstamm (Nr. 38): Spalten sind in der CSV-Datei freiwillig
EXTENDED_FIELDS: tuple[str, ...] = IMPORT_FIELDS[5:]
REQUIRED_FOR_NEW: tuple[str, ...] = ("first_name", "last_name")
# Felder, die im ausdrücklichen „Feld leeren“-Modus geleert werden dürfen (CSV-007).
# Namen sind Pflichtfelder und können nie geleert werden.
CLEARABLE: tuple[str, ...] = ("birth_date", "birth_place", "entry_date", *EXTENDED_FIELDS)
DATE_FIELDS: tuple[str, ...] = ("birth_date", "entry_date", "contract_start")

FIELD_LABELS: dict[str, str] = {
    "customer_number": "Kundennummer",
    "first_name": "Vorname",
    "last_name": "Nachname",
    "birth_date": "Geburtsdatum",
    "birth_place": "Geburtsort",
    "entry_date": "Eintrittsdatum",
    "salutation": "Anrede",
    "street": "Straße",
    "house_number": "Hausnummer",
    "postal_code": "PLZ",
    "city": "Ort",
    "district": "Ortsteil",
    "contract_start": "Vertragsbeginn",
    "personnel_number": "Personalnummer",
    "department": "Fachbereich",
    "is_active": "Aktivstatus",
    "photo": "Profilfoto",
}

Changes = dict[str, tuple[Any, Any]]


def to_json(value: Any) -> Any:
    return value.isoformat() if isinstance(value, date) else value


def from_json(field: str, value: Any) -> Any:
    if value is not None and field in DATE_FIELDS:
        return date.fromisoformat(value)
    return value


def serialize_values(values: dict[str, Any]) -> dict[str, Any]:
    return {k: to_json(v) for k, v in values.items()}


def deserialize_values(values: dict[str, Any]) -> dict[str, Any]:
    return {k: from_json(k, v) for k, v in values.items()}


def serialize_changes(changes: Changes) -> dict[str, list[Any]]:
    return {f: [to_json(old), to_json(new)] for f, (old, new) in changes.items()}


def compute_changes(
    client: Client | None,
    values: dict[str, Any],
    *,
    clear_empty: bool = False,
    fields: tuple[str, ...] = IMPORT_FIELDS,
) -> Changes:
    """Ermittelt nur tatsächlich abweichende Felder.

    - `None` bedeutet „Feld war in der Quelle leer“ und überschreibt standardmäßig nichts.
    - Nur mit `clear_empty=True` werden leere Quellwerte in `CLEARABLE`-Feldern übernommen.
    """
    changes: Changes = {}
    for field in fields:
        if field not in values:
            continue
        new = values[field]
        old = getattr(client, field) if client is not None else None
        if new is None and (client is None or not clear_empty or field not in CLEARABLE):
            continue
        if old != new:
            changes[field] = (old, new)
    return changes


def record_history(
    db: Session,
    client: Client,
    changes: Changes,
    *,
    actor_id: uuid.UUID | None,
    source: str,
    import_job_id: uuid.UUID | None = None,
    reason: str | None = None,
) -> None:
    db.add(
        ClientHistory(
            client_id=client.id,
            changed_by=actor_id,
            source=source,
            import_job_id=import_job_id,
            reason=reason,
            changes=serialize_changes(changes),
        )
    )


def apply_changes(
    db: Session,
    client: Client,
    changes: Changes,
    *,
    actor_id: uuid.UUID | None,
    source: str,
    import_job_id: uuid.UUID | None = None,
    reason: str | None = None,
) -> None:
    """Setzt Änderungen, erhöht die Version, schreibt den Verlauf. Ohne Änderungen: nichts."""
    if not changes:
        return
    for field, (_, new) in changes.items():
        setattr(client, field, new)
    client.version = (client.version or 0) + 1
    record_history(
        db,
        client,
        changes,
        actor_id=actor_id,
        source=source,
        import_job_id=import_job_id,
        reason=reason,
    )


def create_client(
    db: Session,
    customer_number: str,
    values: dict[str, Any],
    *,
    actor_id: uuid.UUID | None,
    source: str,
    import_job_id: uuid.UUID | None = None,
) -> Client:
    present = {k: v for k, v in values.items() if v is not None}
    client = Client(customer_number=customer_number, **present)
    client.version = 1
    db.add(client)
    db.flush()
    changes: Changes = {"customer_number": (None, customer_number)}
    changes.update({k: (None, v) for k, v in present.items()})
    record_history(
        db, client, changes, actor_id=actor_id, source=source, import_job_id=import_job_id
    )
    return client
