"""Datenmodell (Pflichtenheft §11) – Stand P1: Identität, Gruppen, Zuordnungen, Klienten-Kern.

Alle Zeitstempel sind UTC (DB-002). Kundennummern sind Text (DB-001).
"""

import uuid
from datetime import UTC, date, datetime, time
from enum import StrEnum

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def as_utc(value: datetime) -> datetime:
    """SQLite liefert naive Datumswerte; PostgreSQL liefert aware. Beides vereinheitlichen."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


class Role(StrEnum):
    """Anwendungsrollen (Pflichtenheft §4.1)."""

    SYSTEM_ADMIN = "system_admin"  # Technik, Benutzer-/Rollenverwaltung – kein Fachzugriff
    ORG_ADMIN = "org_admin"  # Gruppen, Zuordnungen, Klientenstammdaten
    DIRECTORY_ADMIN = "directory_admin"  # LDAP-/AD-Konfiguration (AUTH-006)
    LEAD = "lead"  # Leitung/Fachadministration
    STAFF = "staff"  # Mitarbeiter/Betreuungskraft
    AUDITOR = "auditor"  # Prüfer/Revision


#: Bezeichnungen wie in der Oberfläche (frontend/src/api.ts, ROLE_LABELS)
ROLE_LABELS: dict[str, str] = {
    "system_admin": "Systemadministration",
    "org_admin": "Organisationsadministration",
    "directory_admin": "Verzeichnis-Administration (AD)",
    "lead": "Leitung",
    "staff": "Betreuungskraft",
    "auditor": "Prüfung/Revision",
}

#: Wer den Reiter doku sieht (Nr. 40): Die Systemadministration hat keinen Fachzugriff
DOKU_ROLES = frozenset(
    {Role.STAFF.value, Role.LEAD.value, Role.ORG_ADMIN.value, Role.AUDITOR.value}
)
#: Rollen mit Sys-Rechten (HL-402, TA-P01): nur für lokale Konten, immer mit Zwei-Faktor
#: (TA-P03) und nie zusammen mit einer doku-Rolle auf demselben Konto (TA-A04, TA-P01a)
SYS_ROLES = frozenset({Role.SYSTEM_ADMIN.value, Role.DIRECTORY_ADMIN.value})


class AuthSource(StrEnum):
    LOCAL = "local"
    LDAP = "ldap"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(150), unique=True)  # immer kleingeschrieben
    display_name: Mapped[str] = mapped_column(String(200))
    auth_source: Mapped[str] = mapped_column(String(10), default=AuthSource.LOCAL)
    # Stabile Verzeichniskennung (objectGUID) – nicht der Anzeigename (MA-001)
    directory_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Eigenes Profil (freiwillige Angaben, vom Benutzer selbst gepflegt)
    email: Mapped[str | None] = mapped_column(String(254))
    avatar_file: Mapped[str | None] = mapped_column(String(40))
    avatar_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Von der Administration gesetztes Passwort (z. B. per Willkommens-E-Mail verschickt):
    # bis zur eigenen Änderung ist nur die Passwortänderung erlaubt (Nr. 39)
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False)
    # AD-Konten: letzte Prüfung gegen das Verzeichnis (Gruppe, Konto aktiv – AUTH-007)
    directory_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # AD-Konten: seit wann nicht mehr in der VAMIREO-Gruppe; nach Frist wird gesperrt (Nr. 46)
    directory_missing_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Zwei-Faktor-Anmeldung (HL-401, TA-P02): TOTP-Geheimnis nur verschlüsselt (app.core.crypto)
    mfa_secret_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    #: Während der Einrichtung, bis der erste Code bestätigt ist
    mfa_pending_secret_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    mfa_enabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    #: Zuletzt verwendeter Zeitschritt – jeder Code gilt nur einmal
    mfa_last_step: Mapped[int | None] = mapped_column(BigInteger)
    #: Argon2-Hashes der noch nicht verwendeten Wiederherstellungscodes
    mfa_recovery_hashes: Mapped[list | None] = mapped_column(JSON)

    roles: Mapped[list["UserRole"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
        foreign_keys="UserRole.user_id",
    )

    __table_args__ = (
        CheckConstraint("auth_source IN ('local', 'ldap')", name="auth_source"),
        CheckConstraint(
            "auth_source = 'ldap' OR directory_id IS NULL", name="directory_id_only_ldap"
        ),
    )

    @property
    def assigned_role_names(self) -> set[str]:
        """Alle eingetragenen Rollen, auch unwirksame (Anzeige in der Benutzerverwaltung)."""
        return {r.role for r in self.roles}

    @property
    def role_names(self) -> set[str]:
        """Wirksame Rollen: Sys-Rollen gelten an AD-Konten nie (HL-402, TA-P01)."""
        names = self.assigned_role_names
        if self.auth_source != AuthSource.LOCAL:
            names -= SYS_ROLES
        return names

    @property
    def mfa_enabled(self) -> bool:
        return self.mfa_enabled_at is not None and self.mfa_secret_enc is not None

    @property
    def mfa_required(self) -> bool:
        """Konten mit Sys-Rechten brauchen immer Zwei-Faktor (TA-P03), andere freiwillig."""
        return self.auth_source == AuthSource.LOCAL and bool(self.role_names & SYS_ROLES)


class UserRole(Base):
    __tablename__ = "user_roles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(30), primary_key=True)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    granted_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))

    user: Mapped[User] = relationship(back_populates="roles", foreign_keys=[user_id])


class RolePermission(Base):
    """Recht je Rolle (konfigurierbar, Entscheidung Nr. 26). Fehlt die Zeile: kein Recht."""

    __tablename__ = "role_permissions"

    role: Mapped[str] = mapped_column(String(30), primary_key=True)
    permission: Mapped[str] = mapped_column(String(64), primary_key=True)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    granted_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class AuthSession(Base):
    """Serverseitige Sitzung; im Cookie steht nur ein zufälliges Token (AUTH-008)."""

    __tablename__ = "auth_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    csrf_token: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    #: Zweiter Faktor in dieser Sitzung bestätigt (HL-401)
    mfa_passed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    __table_args__ = (Index("ix_auth_sessions_user_id", "user_id"),)


class Department(TimestampMixin, Base):
    """Fachbereich (z. B. Werkstatt, Wohnen) – zentral in VAMIREO.sys gepflegt."""

    __tablename__ = "departments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class CareGroup(TimestampMixin, Base):
    """Organisatorische Gruppe (GR-001), z. B. „Tischlerei“ oder „Außenarbeitsplätze Nord“."""

    __tablename__ = "care_groups"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    department_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("departments.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    department_ref: Mapped[Department] = relationship(lazy="joined")

    @property
    def department(self) -> str:
        """Name des Fachbereichs (Anzeige)."""
        return self.department_ref.name if self.department_ref else ""


class Client(TimestampMixin, Base):
    """Klient (KL-001). `is_active = False` bedeutet archiviert (KL-004) – nie physisch löschen."""

    __tablename__ = "clients"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Fremdschlüssel des führenden Systems – Text, nach Anlage nur per Korrekturprozess änderbar
    customer_number: Mapped[str] = mapped_column(String(50), unique=True)
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    birth_date: Mapped[date | None] = mapped_column(Date)
    birth_place: Mapped[str | None] = mapped_column(String(100))
    entry_date: Mapped[date | None] = mapped_column(Date)
    department: Mapped[str | None] = mapped_column(String(100))
    # Erweiterter Klientenstamm aus dem führenden System (Nr. 38) – Nummern und PLZ sind Text
    salutation: Mapped[str | None] = mapped_column(String(30))
    street: Mapped[str | None] = mapped_column(String(100))
    house_number: Mapped[str | None] = mapped_column(String(20))
    postal_code: Mapped[str | None] = mapped_column(String(10))
    city: Mapped[str | None] = mapped_column(String(100))
    district: Mapped[str | None] = mapped_column(String(100))
    contract_start: Mapped[date | None] = mapped_column(Date)
    personnel_number: Mapped[str | None] = mapped_column(String(50))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    # Optimistisches Locking für manuelle Bearbeitung (vgl. DOK-010)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    # Zufälliger Dateiname in der geschützten Ablage – nie aus Name/ID ableitbar (KL-002)
    photo_file: Mapped[str | None] = mapped_column(String(64))
    photo_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ClientHistory(Base):
    """Änderungsverlauf der Stammdaten (KL-001). Enthält alte/neue Werte – daher nur für
    Organisationsadministration sichtbar und per Trigger unveränderlich (DB-001)."""

    __tablename__ = "client_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"))
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    # manual | import | correction | archive | restore | photo
    source: Mapped[str] = mapped_column(String(20))
    import_job_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("csv_import_jobs.id"))
    reason: Mapped[str | None] = mapped_column(String(500))
    # {"feld": [alt, neu]} – Datumswerte als ISO-Text
    changes: Mapped[dict] = mapped_column(JSON)

    __table_args__ = (Index("ix_client_history_client", "client_id", "changed_at"),)


class CsvImportJob(Base):
    """Importvorgang (CSV-005, CSV-008). Die Rohdatei wird nie gespeichert; die geparsten
    Zeilen nur bis zur Ausführung bzw. höchstens `import_staging_hours`."""

    __tablename__ = "csv_import_jobs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    file_sha256: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    encoding: Mapped[str] = mapped_column(String(20))
    delimiter: Mapped[str] = mapped_column(String(5))
    date_format: Mapped[str] = mapped_column(String(20))
    clear_empty: Mapped[bool] = mapped_column(Boolean, default=False)
    # preview | executed | discarded | expired
    status: Mapped[str] = mapped_column(String(20), default="preview")
    strategy: Mapped[str | None] = mapped_column(String(20))
    column_mapping: Mapped[dict] = mapped_column(JSON)
    file_errors: Mapped[list] = mapped_column(JSON, default=list)
    file_warnings: Mapped[list] = mapped_column(JSON, default=list)
    preview_counts: Mapped[dict] = mapped_column(JSON, default=dict)
    result_counts: Mapped[dict | None] = mapped_column(JSON)
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    executed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_csv_import_jobs_created_at", "created_at"),)


class CsvImportRow(Base):
    __tablename__ = "csv_import_rows"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("csv_import_jobs.id", ondelete="CASCADE"))
    line: Mapped[int] = mapped_column(Integer)
    customer_number: Mapped[str | None] = mapped_column(String(50))
    # new | changed | unchanged | error  (nach Ausführung ggf. skipped)
    status: Mapped[str] = mapped_column(String(20))
    # Geparste Werte und {feld: [alt, neu]} – personenbezogen, werden gelöscht (purge)
    data: Mapped[dict | None] = mapped_column(JSON)
    changes: Mapped[dict | None] = mapped_column(JSON)
    # Dauerhaft: nur Feldnamen und Meldungen ohne Werte
    changed_fields: Mapped[list] = mapped_column(JSON, default=list)
    errors: Mapped[list] = mapped_column(JSON, default=list)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    client_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("clients.id"))

    __table_args__ = (Index("ix_csv_import_rows_job", "job_id", "line"),)


class ValidityMixin:
    """Zeitlich begrenzte Zuordnung (AUTH-003). Ende ist exklusiv."""

    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class ClientGroupMembership(ValidityMixin, Base):
    __tablename__ = "client_group_memberships"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"))
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("care_groups.id"))

    __table_args__ = (
        Index("ix_client_group_memberships_client", "client_id"),
        Index("ix_client_group_memberships_group", "group_id"),
    )


class UserGroupMembership(ValidityMixin, Base):
    __tablename__ = "user_group_memberships"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("care_groups.id"))

    __table_args__ = (
        Index("ix_user_group_memberships_user", "user_id"),
        Index("ix_user_group_memberships_group", "group_id"),
    )


class ClientAssignment(ValidityMixin, Base):
    """Direkte Zuordnung Mitarbeiter ↔ Klient (AUTH-002)."""

    __tablename__ = "client_assignments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"))

    __table_args__ = (
        Index("ix_client_assignments_user", "user_id"),
        Index("ix_client_assignments_client", "client_id"),
    )


class AuditEvent(Base):
    """Prüfprotokoll – nur Metadaten, keine Inhalte (SEC-003, AUTH-009)."""

    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Bewusst ohne Fremdschlüssel: das Protokoll überdauert gelöschte Konten (Nr. 47)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    action: Mapped[str] = mapped_column(String(80))
    entity: Mapped[str | None] = mapped_column(String(80))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict | None] = mapped_column(JSON)

    __table_args__ = (
        Index("ix_audit_events_occurred_at", "occurred_at"),
        Index("ix_audit_events_entity", "entity", "entity_id"),
    )


# =========================================================================== Dokumentation (P3)


class DocType(StrEnum):
    """DOK-002: fachlich getrennte Dokumentationstypen."""

    CARE = "care"  # Betreuungsdokumentation
    GROUP = "group"  # Gruppendokumentation
    MEASURE = "measure"  # Maßnahmennachweis
    QUICK = "quick"  # Schnelldokumentation (nur als Entwurf)


class DocStatus(StrEnum):
    """DOK-007: Entwurf → Finalisiert → (ggf.) Korrigiert."""

    DRAFT = "draft"
    FINAL = "final"
    CORRECTED = "corrected"


class Attendance(StrEnum):
    PRESENT = "present"
    ABSENT = "absent"
    EXCUSED = "excused"


class AckStatus(StrEnum):
    """Quittierungsstatus je Teilnehmer (DOK-005, SIG-003). Ab P4 per Unterschrift gesetzt."""

    NOT_REQUIRED = "not_required"
    PENDING = "pending"
    ACKNOWLEDGED = "acknowledged"
    REFUSED = "refused"


class DocCategory(TimestampMixin, Base):
    """Kategorien für Dokumentationen (DOK-009) – von der Organisationsadministration gepflegt."""

    __tablename__ = "doc_categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Documentation(Base):
    """Dokumentation (DOK-001). Inhalt einer finalisierten Dokumentation ändert sich nur über
    eine neue Version mit Begründung (DOK-006); jede Version liegt unveränderlich in
    `documentation_versions`."""

    __tablename__ = "documentations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    doc_type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default=DocStatus.DRAFT)
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    # Vom Gerät vergebene Kennung einer offline erfassten Notiz – verhindert Dubletten,
    # wenn die Übertragung wiederholt wird (ADR 0007).
    client_ref: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    # DOK-008: Erfassungszeit (Server, UTC) getrennt vom fachlichen Leistungsdatum
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    service_date: Mapped[date] = mapped_column(Date)
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)
    category_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("doc_categories.id"))
    group_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("care_groups.id"))
    title: Mapped[str | None] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text, default="")
    # Maßnahmennachweis (DOK-005)
    responsible: Mapped[str | None] = mapped_column(String(300))
    materials: Mapped[str | None] = mapped_column(Text)
    # Betreuungsdokumentation – fachliche Struktur der Eingliederungshilfe
    goal: Mapped[str | None] = mapped_column(Text)  # Betreuungs-/Förderziel (Teilhabeziel)
    action_taken: Mapped[str | None] = mapped_column(Text)  # Durchgeführte Maßnahme
    outcome: Mapped[str | None] = mapped_column(Text)  # Ergebnis / Reaktion des Klienten
    follow_up: Mapped[str | None] = mapped_column(Text)  # Weiterer Handlungsbedarf
    involved_persons: Mapped[str | None] = mapped_column(Text)  # Beteiligte Personen (Freitext)
    # DOK-010: optimistisches Locking
    lock_version: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    # Anzahl finalisierter Versionen (0 = noch Entwurf)
    version_no: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    finalized_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finalized_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))

    involved_staff: Mapped[list["DocumentationStaff"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin", order_by="DocumentationStaff.position"
    )
    participants: Mapped[list["DocumentationParticipant"]] = relationship(
        back_populates="documentation",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="DocumentationParticipant.position",
    )

    __table_args__ = (
        CheckConstraint("doc_type IN ('care', 'group', 'measure', 'quick')", name="doc_type"),
        CheckConstraint("status IN ('draft', 'final', 'corrected')", name="status"),
        CheckConstraint("status = 'draft' OR doc_type <> 'quick'", name="quick_only_draft"),
        Index("ix_documentations_service_date", "service_date"),
        Index("uq_documentations_author_client_ref", "author_id", "client_ref", unique=True),
        Index("ix_documentations_author_status", "author_id", "status"),
    )


class DocumentationParticipant(Base):
    """Teilnehmer bzw. betroffener Klient – je Klient eindeutig verknüpft (DOK-004, SIG-003)."""

    __tablename__ = "documentation_participants"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    documentation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documentations.id", ondelete="CASCADE")
    )
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"))
    position: Mapped[int] = mapped_column(Integer, default=0)
    attendance: Mapped[str | None] = mapped_column(String(20))
    ack_status: Mapped[str] = mapped_column(String(20), default=AckStatus.NOT_REQUIRED)

    documentation: Mapped[Documentation] = relationship(back_populates="participants")

    __table_args__ = (
        UniqueConstraint("documentation_id", "client_id", name="uq_doc_participant"),
        Index("ix_documentation_participants_client", "client_id"),
    )


class DocumentationVersion(Base):
    """Unveränderlicher Stand einer finalisierten Dokumentation (DOK-006). Append-only."""

    __tablename__ = "documentation_versions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    documentation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documentations.id"))
    version_no: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(20))  # final | correction
    reason: Mapped[str | None] = mapped_column(Text)
    snapshot: Mapped[dict] = mapped_column(JSON)
    # SHA-256 über den kanonischen Inhalt – Grundlage für Unterschriften (SIG-002, P4)
    content_hash: Mapped[str] = mapped_column(String(64))

    __table_args__ = (UniqueConstraint("documentation_id", "version_no", name="uq_doc_version"),)


class DocumentationAddendum(Base):
    """Nachtrag zu einer finalisierten Dokumentation, ohne den Inhalt zu verändern (DOK-006)."""

    __tablename__ = "documentation_addenda"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    documentation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documentations.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    text: Mapped[str] = mapped_column(Text)

    __table_args__ = (Index("ix_documentation_addenda_doc", "documentation_id", "created_at"),)


class Signature(Base):
    """Elektronisch erfasste Unterschrift/Quittierung (SIG-001 … SIG-005) – KEINE qualifizierte
    elektronische Signatur nach eIDAS. Gebunden an eine konkrete Dokumentationsversion und deren
    Inhalts-Hash; je Klient bzw. Mitarbeiter einzeln (SIG-003). Append-only per Trigger."""

    __tablename__ = "signatures"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    documentation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documentations.id"))
    version_no: Mapped[int] = mapped_column(Integer)
    # Hash der unterschriebenen Fassung zum Zeitpunkt der Unterschrift (SIG-002/004)
    content_hash: Mapped[str] = mapped_column(String(64))
    signer_kind: Mapped[str] = mapped_column(String(20))  # client | employee
    client_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("clients.id"))
    signer_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    # Erfassungskontext: wer hat das Gerät bedient, womit, wann (Serverzeit)
    captured_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    pointer_type: Mapped[str] = mapped_column(String(10))  # touch | pen | mouse
    image_file: Mapped[str] = mapped_column(String(64))
    image_sha256: Mapped[str] = mapped_column(String(64))

    __table_args__ = (
        CheckConstraint("signer_kind IN ('client', 'employee')", name="signer_kind"),
        CheckConstraint(
            "(signer_kind = 'client' AND client_id IS NOT NULL AND signer_user_id IS NULL) OR "
            "(signer_kind = 'employee' AND signer_user_id IS NOT NULL AND client_id IS NULL)",
            name="signer_consistent",
        ),
        UniqueConstraint("documentation_id", "version_no", "client_id", name="uq_signature_client"),
        UniqueConstraint(
            "documentation_id", "version_no", "signer_user_id", name="uq_signature_employee"
        ),
        Index("ix_signatures_documentation", "documentation_id", "version_no"),
    )


class DocumentationStaff(Base):
    """Beteiligte Mitarbeiter bei gemeinsamer Betreuung (zusätzlich zum Verfasser)."""

    __tablename__ = "documentation_staff"

    documentation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documentations.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, default=0)


class Attachment(Base):
    """Datei-Anhang (DAT-001 … DAT-003). Gespeichert unter zufälligem Namen außerhalb des
    Webverzeichnisses; Abruf nur über die API mit Rechteprüfung. Nicht ausführbar."""

    __tablename__ = "attachments"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    documentation_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documentations.id"))
    filename: Mapped[str] = mapped_column(String(200))  # bereinigter Originalname
    content_type: Mapped[str] = mapped_column(String(100))  # aus dem Inhalt erkannt
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_name: Mapped[str] = mapped_column(String(64))
    # clean = durch Virenscanner geprüft; not_scanned = Scanner deaktiviert (nur Entwicklung)
    scan_status: Mapped[str] = mapped_column(String(20))
    uploaded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Nach Abschluss hinzugefügt → nicht Teil der unterschriebenen/abgeschlossenen Fassung
    after_final: Mapped[bool] = mapped_column(Boolean, default=False)
    # Freigabestatus: active | removed (Entfernen nur bei Entwürfen; Metadaten bleiben)
    status: Mapped[str] = mapped_column(String(20), default="active")
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    removed_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))

    __table_args__ = (Index("ix_attachments_documentation", "documentation_id"),)


class AppSetting(Base):
    """Einfache Einstellungen der Organisation (z. B. Name, Logo-Datei für Berichte)."""

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(50), primary_key=True)
    value: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class KerberosReplay(Base):
    """Bereits verwendete Kerberos-Tickets (Hash), damit jedes nur einmal gilt (TA-SSO22).

    Einträge älter als die Zeittoleranz von Kerberos (5 Minuten) werden beim nächsten Login
    gelöscht; aufbewahrt wird nur der SHA-256-Hash, nie das Ticket.
    """

    __tablename__ = "kerberos_replay"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (Index("ix_kerberos_replay_seen_at", "seen_at"),)


# ================================================================ Kontakte (Klientenakte)


class ContactRole(TimestampMixin, Base):
    """Rolle einer Kontaktperson (z. B. Arzt/Ärztin, Gesetzliche Betreuung, Kostenträger)."""

    __tablename__ = "contact_roles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class ContactPersonRole(Base):
    __tablename__ = "contact_person_roles"

    person_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("contact_persons.id", ondelete="CASCADE"), primary_key=True
    )
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contact_roles.id"), primary_key=True)

    role: Mapped[ContactRole] = relationship(lazy="joined")


class ContactPerson(TimestampMixin, Base):
    """Externe Person oder Stelle mit Bezug zu Klienten (Stammdaten in VAMIREO.sys).
    Wird nie gelöscht, sondern archiviert, damit Zuordnungen nachvollziehbar bleiben."""

    __tablename__ = "contact_persons"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(20), default="person")  # person | organization
    title: Mapped[str | None] = mapped_column(String(50))  # z. B. Dr. med.
    first_name: Mapped[str | None] = mapped_column(String(100))
    last_name: Mapped[str | None] = mapped_column(String(100))
    organization: Mapped[str | None] = mapped_column(String(200))  # Praxis, Behörde, Träger
    street: Mapped[str | None] = mapped_column(String(200))
    postal_code: Mapped[str | None] = mapped_column(String(10))
    city: Mapped[str | None] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(50))
    mobile: Mapped[str | None] = mapped_column(String(50))
    email: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)
    # Die Person hat zugestimmt, unter der Mobilnummer per WhatsApp informiert zu werden
    whatsapp_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    roles: Mapped[list[ContactPersonRole]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )

    __table_args__ = (
        CheckConstraint("kind IN ('person', 'organization')", name="kind"),
        CheckConstraint("last_name IS NOT NULL OR organization IS NOT NULL", name="name_present"),
        Index("ix_contact_persons_last_name", "last_name"),
    )

    @property
    def display_name(self) -> str:
        if self.kind == "organization" or not self.last_name:
            return self.organization or ""
        parts = [self.title, self.first_name, self.last_name]
        return " ".join(p for p in parts if p)


class ClientContact(Base):
    """Zuordnung Kontaktperson ↔ Klient (n:m) mit Rolle und Zeitraum (Beginn, optional Ende).
    Beendete Zuordnungen bleiben als Historie erhalten."""

    __tablename__ = "client_contacts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"))
    person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contact_persons.id"))
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contact_roles.id"))
    valid_from: Mapped[date] = mapped_column(Date)
    valid_until: Mapped[date | None] = mapped_column(Date)  # einschließlich
    is_emergency: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))

    person: Mapped[ContactPerson] = relationship(lazy="joined")
    role: Mapped[ContactRole] = relationship(lazy="joined")

    __table_args__ = (
        CheckConstraint("valid_until IS NULL OR valid_until >= valid_from", name="period"),
        Index("ix_client_contacts_client", "client_id"),
        Index("ix_client_contacts_person", "person_id"),
    )


# ================================================================ Klientenakte: Dokumente,
# Hinweise, Einwilligungen


class ClientDocType(TimestampMixin, Base):
    """Dokumentart für Dateien der Klientenakte (z. B. Gesamtplan, Bescheid, Vertrag)."""

    __tablename__ = "client_doc_types"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class ClientDocument(Base):
    """Datei in der Klientenakte (DAT-001 … DAT-003). Archivieren statt Löschen."""

    __tablename__ = "client_documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"))
    doc_type_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("client_doc_types.id"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(String(1000))
    document_date: Mapped[date | None] = mapped_column(Date)  # Datum des Schriftstücks
    valid_until: Mapped[date | None] = mapped_column(Date)  # z. B. Ende eines Bescheids
    review_on: Mapped[date | None] = mapped_column(Date)  # Wiedervorlage
    filename: Mapped[str] = mapped_column(String(200))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_name: Mapped[str] = mapped_column(String(64))
    scan_status: Mapped[str] = mapped_column(String(20))
    uploaded_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | archived
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    archive_reason: Mapped[str | None] = mapped_column(String(500))

    doc_type: Mapped[ClientDocType] = relationship(lazy="joined")

    __table_args__ = (Index("ix_client_documents_client", "client_id", "status"),)


class ClientNote(Base):
    """Wichtiger Hinweis / Besonderheit (KL-005) – ohne medizinische Angaben."""

    __tablename__ = "client_notes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"))
    text: Mapped[str] = mapped_column(String(500))
    valid_until: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | archived
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))

    __table_args__ = (Index("ix_client_notes_client", "client_id", "status"),)


class ConsentPurpose(TimestampMixin, Base):
    """Zweck einer Einwilligung. `key` kennzeichnet Zwecke, die die Software selbst prüft
    (z. B. „photo“ für das Profilfoto)."""

    __tablename__ = "consent_purposes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    key: Mapped[str | None] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class ClientConsent(Base):
    """Erklärung zu einer Einwilligung (erteilt/verweigert), optional befristet; Widerruf
    wird ergänzt, nie gelöscht."""

    __tablename__ = "client_consents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"))
    purpose_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("consent_purposes.id"))
    decision: Mapped[str] = mapped_column(String(20))  # granted | refused
    declared_on: Mapped[date] = mapped_column(Date)
    given_by: Mapped[str] = mapped_column(String(200))  # z. B. „Klientin selbst“
    valid_until: Mapped[date | None] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(String(500))
    document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("client_documents.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    revoked_on: Mapped[date | None] = mapped_column(Date)
    revoked_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    revoke_note: Mapped[str | None] = mapped_column(String(500))

    purpose: Mapped[ConsentPurpose] = relationship(lazy="joined")

    __table_args__ = (
        CheckConstraint("decision IN ('granted', 'refused')", name="decision"),
        Index("ix_client_consents_client", "client_id", "purpose_id"),
    )


class ClientFavorite(Base):
    """Persönlicher Favorit eines Benutzers („Meine Klienten“). Gewährt keinen Zugriff –
    angezeigt werden Favoriten nur, solange der Klient ohnehin zugänglich ist."""

    __tablename__ = "client_favorites"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("clients.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ----------------------------------------------------------------- Mitteilungen (ADR 0006)


class PhonePurpose(TimestampMixin, Base):
    """Zweck einer Rufnummer und zugleich Anlass einer Mitteilung (Kontakt, Notfallinfo,
    Terminmitteilung, Marketing …). `key` kennzeichnet Zwecke, die die Software selbst kennt."""

    __tablename__ = "phone_purposes"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    key: Mapped[str | None] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class ClientPhone(Base):
    """Rufnummer eines Klienten (E.164, als Text). Die zugeordneten Zwecke legen fest, für
    welche Mitteilungen die Nummer verwendet werden darf."""

    __tablename__ = "client_phones"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"))
    number: Mapped[str] = mapped_column(String(20))
    label: Mapped[str | None] = mapped_column(String(100))  # z. B. Handy, Festnetz Wohnheim
    whatsapp_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(20), default="active")  # active | archived
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    purposes: Mapped[list["ClientPhonePurpose"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )

    __table_args__ = (
        CheckConstraint("status IN ('active', 'archived')", name="status"),
        Index("ix_client_phones_client", "client_id", "status"),
    )


class ClientPhonePurpose(Base):
    __tablename__ = "client_phone_purposes"

    phone_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("client_phones.id", ondelete="CASCADE"), primary_key=True
    )
    purpose_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("phone_purposes.id"), primary_key=True)


class MessageTemplate(TimestampMixin, Base):
    """Textvorlage für Mitteilungen. WhatsApp verlangt für Nachrichten, die von der
    Einrichtung ausgehen, bei Meta freigegebene Vorlagen – `whatsapp_name` ist deren Name."""

    __tablename__ = "message_templates"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    purpose_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("phone_purposes.id"))
    whatsapp_name: Mapped[str] = mapped_column(String(100))
    language: Mapped[str] = mapped_column(String(10), default="de")
    # Text mit Platzhaltern {{1}}, {{2}} … – muss der bei Meta freigegebenen Vorlage entsprechen
    body: Mapped[str] = mapped_column(String(1024))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class MessageBatch(Base):
    """Ein Versandvorgang (an einen Klienten oder eine Gruppe). Der Text enthält keine
    klientenbezogenen Angaben, sondern die allgemeine Mitteilung."""

    __tablename__ = "message_batches"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    purpose_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("phone_purposes.id"))
    template_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("message_templates.id"))
    template_name: Mapped[str] = mapped_column(String(100))
    body: Mapped[str] = mapped_column(String(2048))
    # Werte für die Platzhalter der Vorlage, in Reihenfolge
    params: Mapped[list] = mapped_column(JSON, default=list)
    target_kind: Mapped[str] = mapped_column(String(10))  # client | group
    target_client_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("clients.id"))
    target_group_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("care_groups.id"))

    recipients: Mapped[list["MessageRecipient"]] = relationship(
        cascade="all, delete-orphan", lazy="selectin"
    )

    __table_args__ = (
        CheckConstraint("target_kind IN ('client', 'group')", name="target_kind"),
        Index("ix_message_batches_created", "created_by", "created_at"),
    )


class MessageRecipient(Base):
    __tablename__ = "message_recipients"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    batch_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("message_batches.id", ondelete="CASCADE")
    )
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"))
    # None = der Klient selbst, sonst die Kontaktperson (Angehörige, gesetzliche Betreuung …)
    contact_person_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contact_persons.id"))
    recipient_name: Mapped[str] = mapped_column(String(250))
    number: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    provider_message_id: Mapped[str | None] = mapped_column(String(128))
    error_code: Mapped[str | None] = mapped_column(String(100))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'sent', 'delivered', 'read', 'failed')", name="status"
        ),
        Index("ix_message_recipients_batch", "batch_id"),
        Index("ix_message_recipients_provider", "provider_message_id"),
    )


# ------------------------------------------------------------------ E-Mail-Warteschlange

#: Arten und Zustände der Versandaufträge (HL-103, übernommen aus ADR 0012 Nr. 6–8)
MAIL_KINDS = ("version_notice",)
MAIL_STATUSES = (
    "pending",  # wartet (auch nach vorübergehendem Fehler)
    "sending",  # vor dem Senden festgeschrieben
    "sent",
    "suppressed",  # veraltet, z. B. Empfänger nicht mehr aktiv
    "skipped",  # keine Adresse hinterlegt
    "failed",
    "review",  # Absturz während des Versands – Systemadministration entscheidet
    "discarded",
)
#: Zustände, in denen ein Auftrag abgeschlossen ist
MAIL_FINAL = ("sent", "suppressed", "skipped", "failed", "discarded")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class MailJob(Base):
    """Versandauftrag (Outbox). Enthält keine Inhalte und keine Adressen, nur Verweise.

    Betreff und Text entstehen erst beim Versand. ``meta`` nimmt nur Angaben ohne Personenbezug
    auf (z. B. Versionsnummern).
    """

    __tablename__ = "mail_jobs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(20))
    recipient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(12), default="pending")
    #: Grund bei „unterdrückt“ oder „übersprungen“ (ohne Inhalte)
    reason: Mapped[str | None] = mapped_column(String(30))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    claimed_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error_category: Mapped[str | None] = mapped_column(String(30))
    last_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dedupe_key: Mapped[str] = mapped_column(String(160), unique=True)

    __table_args__ = (
        CheckConstraint(_in("kind", MAIL_KINDS), name="kind"),
        CheckConstraint(_in("status", MAIL_STATUSES), name="status"),
        Index("ix_mail_jobs_due", "status", "next_attempt_at"),
    )
