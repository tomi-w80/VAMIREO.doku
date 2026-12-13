"""Übernahme der doku-Daten aus dem VAMIREO-Gesamtsystem 0.37.5 (HL-301, HL-303–HL-306).

Die Ausfuhr (``scripts/export-from-vamireo``) erzeugt ein Tar-Paket mit

- ``manifest.json``: Format, Migrationsstand, Zeilenzahlen je Tabelle, Prüfsummen der Dateien,
- ``daten.sql``: Ausgabe von ``pg_dump --data-only`` für die feste Tabellenliste (``TABLES``)
  und ``alembic_version``,
- ``dateien/<ordner>/…``: die vier Dateiordner aus ``/data/files``.

Das Einspielen prüft alles vorab, lädt die Daten in temporäre Tabellen und übernimmt sie in
**einer** Transaktion in die Zieltabellen. Rollen, Rechte und Audit-Einträge von VAMIREO.erp und
VAMIREO.project fallen dabei heraus, Anmeldesitzungen werden nicht ausgeführt. Das Protokoll
enthält nur Zahlen und Prüfsummen – keine Inhalte, Namen oder Kennungen (SEC-003).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import tarfile
import uuid
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import IO

from sqlalchemy import Engine, text

from app.db.base import Base
from app.models import Role
from app.permissions import PERMISSIONS

FORMAT = "vamireo-doku-uebernahme/1"
#: Migrationsstand der Quelle VAMIREO 0.37.5 (HL-305). Jeder andere Stand braucht eine Anpassung.
SOURCE_REVISION = "0042"
#: Dateiordner unter /data/files, die übernommen werden (HL-301)
FILE_DIRS = ("photos", "attachments", "signatures", "organization")
#: Tabellen des Ziels, die nicht übernommen werden: Anmeldesitzungen (HL-303), die neue
#: Mail-Warteschlange (die Versandaufträge der Quelle gehören zu VAMIREO.project) und die
#: Wiederholungssperre der Windows-Anmeldung (HL-403, gibt es in der Quelle nicht).
NOT_TRANSFERRED = frozenset({"auth_sessions", "mail_jobs", "kerberos_replay"})
#: Einstellungen, die das Ziel selbst führt (Versionshinweis, Lebenszeichen des Workers)
OWN_SETTINGS = ("announced_version", "worker_seen")
#: Enthält eine dieser Tabellen im Ziel Zeilen, gilt das Ziel als bereits benutzt (HL-305).
DOKU_DATA = (
    "users",
    "clients",
    "care_groups",
    "documentations",
    "client_documents",
    "contact_persons",
    "attachments",
    "signatures",
    "message_batches",
    "csv_import_jobs",
)
TABLES: tuple[str, ...] = tuple(
    t.name for t in Base.metadata.sorted_tables if t.name not in NOT_TRANSFERRED
)


class TransferError(Exception):
    """Übernahme abgebrochen; die Meldung enthält keine Inhalte."""


@dataclass
class TableResult:
    name: str
    source: int
    filtered: int = 0
    added: int = 0  # Rechte, die es in der Quelle noch nicht gab (Standardwerte ergänzt)
    target: int = 0

    @property
    def expected(self) -> int:
        return self.source - self.filtered + self.added


@dataclass
class FileResult:
    folder: str
    source_count: int
    source_checksum: str
    target_count: int = 0
    target_checksum: str = ""


@dataclass
class Protocol:
    started: datetime
    tables: list[TableResult] = field(default_factory=list)
    files: list[FileResult] = field(default_factory=list)
    finished: datetime | None = None
    ok: bool = False

    def lines(self) -> Iterator[str]:
        yield "Übernahmeprotokoll VAMIREO.doku (HL-306) – nur Zahlen und Prüfsummen"
        yield f"Beginn: {self.started.isoformat(timespec='seconds')}"
        yield f"Quelle: Migrationsstand {SOURCE_REVISION} (VAMIREO 0.37.5)"
        yield ""
        yield f"{'Tabelle':<28} {'Quelle':>8} {'gefiltert':>10} {'ergänzt':>8} {'Ziel':>8}"
        for t in self.tables:
            yield (
                f"{t.name:<28} {t.source:>8} {t.filtered:>10} {t.added:>8} {t.target:>8}"
                + ("" if t.target == t.expected else "  ABWEICHUNG")
            )
        yield ""
        yield f"{'Dateiordner':<14} {'Quelle':>7} {'Ziel':>7}  Prüfsumme (Quelle = Ziel)"
        for f in self.files:
            same = f.source_count == f.target_count and f.source_checksum == f.target_checksum
            yield (
                f"{f.folder:<14} {f.source_count:>7} {f.target_count:>7}  {f.source_checksum[:16]}"
                + ("" if same else f"  ABWEICHUNG (Ziel {f.target_checksum[:16]})")
            )
        yield ""
        if self.finished:
            yield f"Ende: {self.finished.isoformat(timespec='seconds')}"
        yield "Ergebnis: " + ("ohne Abweichung übernommen" if self.ok else "ABGEBROCHEN")


# --------------------------------------------------------------------------- Dateien


def checksum(entries: Iterable[tuple[str, str]]) -> str:
    """Gesamtprüfsumme eines Ordners aus (relativer Pfad, SHA-256) – Reihenfolge egal."""
    digest = hashlib.sha256()
    for rel, sha in sorted(entries):
        digest.update(f"{sha}  {rel}\n".encode())
    return digest.hexdigest()


def scan(folder: Path) -> list[tuple[str, str]]:
    """(relativer Pfad, SHA-256) aller Dateien eines Ordners; fehlender Ordner = leer."""
    if not folder.is_dir():
        return []
    result = []
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        sha = hashlib.sha256()
        with path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                sha.update(chunk)
        result.append((path.relative_to(folder).as_posix(), sha.hexdigest()))
    return result


def extract(stream: IO[bytes], staging: Path) -> None:
    """Tar-Paket aus einem Datenstrom sicher entpacken (keine Links, keine Pfade nach außen)."""
    staging.mkdir(mode=0o700, parents=True)
    with tarfile.open(fileobj=stream, mode="r|*") as tar:
        for member in tar:
            name = Path(member.name)
            if name.is_absolute() or ".." in name.parts:
                raise TransferError("Paket enthält unzulässige Pfade.")
            if not (member.isfile() or member.isdir()):
                raise TransferError("Paket enthält Verweise oder Sonderdateien.")
            tar.extract(member, staging, filter="data")


# --------------------------------------------------------------------------- Datenbank

_COPY = re.compile(r"^COPY public\.(\w+) \(([^)]*)\) FROM stdin;$")


def copy_blocks(sql: Path) -> Iterator[tuple[str, str, list[str]]]:
    """COPY-Blöcke aus einer ``pg_dump --data-only``-Ausgabe: (Tabelle, Spalten, Zeilen)."""
    with sql.open(encoding="utf-8") as fh:
        lines = iter(fh)
        for line in lines:
            match = _COPY.match(line.rstrip("\n"))
            if not match:
                continue  # SET, Kommentare, \restrict u. ä.
            rows = []
            for row in lines:
                if row == "\\.\n" or row == "\\.":
                    break
                rows.append(row)
            else:
                raise TransferError(f"Datenblock der Tabelle {match[1]} ist unvollständig.")
            yield match[1], match[2], rows


def _ident(name: str) -> str:
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", name):
        raise TransferError("Unzulässiger Tabellen- oder Spaltenname im Paket.")
    return f'"{name}"'


def _columns(spec: str) -> str:
    return ", ".join(_ident(c.strip().strip('"')) for c in spec.split(","))


def _count(conn, table: str) -> int:
    return conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


def _filters() -> dict[str, tuple[str, dict]]:
    roles = sorted(r.value for r in Role)
    perms = sorted(p.key for p in PERMISSIONS)
    return {
        "user_roles": ("role = ANY(:roles)", {"roles": roles}),
        "role_permissions": (
            "role = ANY(:roles) AND permission = ANY(:perms)",
            {"roles": roles, "perms": perms},
        ),
        "audit_events": ("action NOT LIKE 'erp.%' AND action NOT LIKE 'project.%'", {}),
        "app_settings": ("key <> ALL(:own)", {"own": list(OWN_SETTINGS)}),
    }


def _load_db(conn, package: Path, manifest: dict, protocol: Protocol) -> None:
    raw = conn.connection.driver_connection
    for name in (*TABLES, "alembic_version"):
        conn.execute(
            text(
                f"CREATE TEMP TABLE {_ident('q_' + name)} (LIKE public.{_ident(name)})"
                " ON COMMIT DROP"
            )
        )
    seen = set()
    with raw.cursor() as cur:
        for table, cols, rows in copy_blocks(package / "daten.sql"):
            if table not in (*TABLES, "alembic_version") or table in seen:
                raise TransferError("Paket enthält eine unerwartete Tabelle.")
            seen.add(table)
            with cur.copy(f"COPY {_ident('q_' + table)} ({_columns(cols)}) FROM STDIN") as cp:
                for row in rows:
                    cp.write(row)
    missing = {*TABLES, "alembic_version"} - seen
    if missing:
        raise TransferError(f"Im Paket fehlen {len(missing)} Tabellen.")

    revisions = conn.execute(text('SELECT version_num FROM "q_alembic_version"')).scalars().all()
    if revisions != [SOURCE_REVISION]:
        raise TransferError(
            f"Migrationsstand der Quelle ist nicht {SOURCE_REVISION} (VAMIREO 0.37.5); "
            "für einen anderen Stand ist eine eigene Anpassung nötig."
        )
    for name in TABLES:
        found = _count(conn, _ident("q_" + name))
        if found != manifest["tabellen"][name]:
            raise TransferError(f"Zeilenzahl der Tabelle {name} passt nicht zur Ausfuhr.")

    for name in DOKU_DATA:
        if _count(conn, f"public.{_ident(name)}"):
            raise TransferError("Die Zieldatenbank enthält bereits doku-Daten.")

    # Kataloge und Standardrechte der Neuinstallation werden durch die der Quelle ersetzt.
    keep = {"audit_events", "app_settings"}
    for name in reversed(TABLES):
        if name not in keep:
            conn.execute(text(f"DELETE FROM public.{_ident(name)}"))

    filters = _filters()
    before = {n: _count(conn, f"public.{_ident(n)}") for n in keep}
    for name in TABLES:
        src = _ident("q_" + name)
        result = TableResult(name, source=_count(conn, src))
        where, params = filters.get(name, ("TRUE", {}))
        if name == "app_settings":
            conn.execute(
                text(
                    f"INSERT INTO public.app_settings SELECT * FROM {src} WHERE {where} "
                    "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, "
                    "updated_at = EXCLUDED.updated_at, updated_by = EXCLUDED.updated_by"
                ),
                params,
            )
        else:
            conn.execute(
                text(f"INSERT INTO public.{_ident(name)} SELECT * FROM {src} WHERE {where}"),
                params,
            )
        result.filtered = (
            result.source
            - conn.execute(text(f"SELECT count(*) FROM {src} WHERE {where}"), params).scalar_one()
        )
        protocol.tables.append(result)

    # Rechte, die es in 0.37.5 noch nicht gab, bekommen ihre Standardwerte (keine Lücke).
    present = set(
        conn.execute(text("SELECT DISTINCT permission FROM public.role_permissions")).scalars()
    )
    rp = next(t for t in protocol.tables if t.name == "role_permissions")
    for perm in PERMISSIONS:
        if perm.key in present:
            continue
        for role in sorted(perm.defaults):
            conn.execute(
                text(
                    "INSERT INTO public.role_permissions (role, permission, granted_at) "
                    "VALUES (:r, :p, now())"
                ),
                {"r": role, "p": perm.key},
            )
            rp.added += 1

    for t in protocol.tables:
        t.target = _count(conn, f"public.{_ident(t.name)}")
        if t.name == "audit_events":
            t.target -= before["audit_events"]
        if t.name == "app_settings":
            # Bereits vorhandene Schlüssel des Ziels zählen nicht als übernommen.
            t.target = conn.execute(
                text(
                    f"SELECT count(*) FROM public.app_settings a "
                    f"WHERE EXISTS (SELECT 1 FROM {_ident('q_app_settings')} q "
                    f"WHERE q.key = a.key AND q.key <> ALL(:own))"
                ),
                {"own": list(OWN_SETTINGS)},
            ).scalar_one()


def run(
    engine: Engine, package: Path, files_dir: Path, *, actor: str = "scripts/import-from-vamireo"
) -> Protocol:
    """Entpacktes Paket einspielen. Bei jeder Abweichung: TransferError, nichts geändert."""
    protocol = Protocol(started=datetime.now(UTC))
    manifest = _manifest(package)

    # Dateien zuerst vollständig prüfen (Quelle laut Ausfuhr = entpacktes Paket)
    for folder in FILE_DIRS:
        listed = [tuple(e) for e in manifest["dateien"].get(folder, [])]
        found = scan(package / "dateien" / folder)
        if sorted(listed) != found:
            raise TransferError(f"Dateien im Ordner {folder} passen nicht zur Ausfuhr.")
        if scan(files_dir / folder):
            raise TransferError("Die Dateiablage des Ziels enthält bereits doku-Dateien.")
        protocol.files.append(FileResult(folder, len(found), checksum(found)))

    moved: list[Path] = []
    try:
        with engine.begin() as conn:
            _load_db(conn, package, manifest, protocol)
            for f in protocol.files:
                src, dst = package / "dateien" / f.folder, files_dir / f.folder
                if not src.is_dir():
                    continue
                if dst.exists():
                    dst.rmdir()  # leer, oben geprüft
                os.replace(src, dst)
                moved.append(dst)
            for f in protocol.files:
                entries = scan(files_dir / f.folder)
                f.target_count, f.target_checksum = len(entries), checksum(entries)
            if any(t.target != t.expected for t in protocol.tables) or any(
                (f.source_count, f.source_checksum) != (f.target_count, f.target_checksum)
                for f in protocol.files
            ):
                raise TransferError("Abweichung zwischen Quelle und Ziel – nichts übernommen.")
            conn.execute(
                text(
                    "INSERT INTO public.audit_events (id, occurred_at, action, entity, details) "
                    "VALUES (:id, now(), 'transfer.imported', 'system', CAST(:d AS json))"
                ),
                {
                    "id": uuid.uuid4(),
                    "d": json.dumps(
                        {
                            "source_revision": SOURCE_REVISION,
                            "rows": sum(t.target for t in protocol.tables),
                            "files": sum(f.target_count for f in protocol.files),
                            "via": actor,
                        }
                    ),
                },
            )
    except Exception:
        for dst in moved:  # Datenbank zurückgerollt – Dateien wieder entfernen
            shutil.rmtree(dst, ignore_errors=True)
        raise
    protocol.finished = datetime.now(UTC)
    protocol.ok = True
    return protocol


def _manifest(package: Path) -> dict:
    try:
        manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise TransferError("manifest.json fehlt oder ist unlesbar.") from exc
    if manifest.get("format") != FORMAT:
        raise TransferError("Unbekanntes Paketformat.")
    if sorted(manifest.get("tabellen", {})) != sorted(TABLES):
        raise TransferError("Tabellenliste der Ausfuhr passt nicht zu dieser Version.")
    return manifest
