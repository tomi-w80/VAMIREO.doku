"""Zugangsdaten per E-Mail an neue Benutzer (Nr. 39, ADR 0008).

Die E-Mail enthält Adresse, Benutzername, Startpasswort und Rollen. Weil ein Passwort per
E-Mail verschickt wird, muss es bei der ersten Anmeldung geändert werden (`must_change_password`).
Das Passwort wird nirgends gespeichert oder protokolliert – nur in diese eine Nachricht geschrieben.
"""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.files import organization as ORG
from app.mail import smtp
from app.models import ROLE_LABELS, AuthSource, CareGroup, User, UserGroupMembership, utcnow


def compose(
    user: User, password: str, organization: str | None, *, reset: bool = False
) -> tuple[str, str]:
    url = get_settings().public_url
    roles = ", ".join(ROLE_LABELS.get(r, r) for r in sorted(user.role_names)) or "noch keine"
    where = f" ({organization})" if organization else ""
    if reset:
        subject = "VAMIREO.doku: Ihr neues Passwort"
        intro = f"für Ihren Zugang zu VAMIREO.doku{where} wurde ein neues Passwort vergeben."
    else:
        subject = "Ihr Zugang zu VAMIREO.doku"
        intro = f"für Sie wurde ein Zugang zu VAMIREO.doku{where} eingerichtet."
    lines = [
        f"Guten Tag {user.display_name},",
        "",
        intro,
        "",
        f"  Adresse:       {url or 'erhalten Sie von Ihrer Administration'}",
        f"  Benutzername:  {user.username}",
        f"  Passwort:      {password}",
        f"  Rollen:        {roles}",
        "",
        "Bitte melden Sie sich an und ändern Sie das Passwort – VAMIREO.doku fordert Sie bei der "
        "ersten Anmeldung dazu auf. Erst danach können Sie mit VAMIREO.doku arbeiten.",
        "",
        "Diese E-Mail enthält ein Passwort. Bitte löschen Sie sie, sobald Sie Ihr Passwort "
        "geändert haben, und geben Sie die Zugangsdaten nicht weiter.",
        "",
        "Falls Sie diese E-Mail nicht erwartet haben, wenden Sie sich bitte an Ihre "
        "Administration.",
    ]
    return subject, "\n".join(lines)


def send(db: Session, user: User, password: str, *, reset: bool = False) -> str:
    """Verschickt die Zugangsdaten. Ergebnis: "sent", "disabled", "no_address" oder Fehlercode."""
    if not smtp.enabled():
        return "disabled"
    if not user.email:
        return "no_address"
    subject, body = compose(user, password, ORG.get(db, ORG.ORG_NAME), reset=reset)
    try:
        smtp.send(user.email, subject, body)
    except smtp.MailError as exc:
        return exc.code
    return "sent"


# ------------------------------------------------- Begrüßung ohne Passwort (AD, Nr. 48)

#: Anlass der Begrüßung ohne Passwort
INFO_KINDS = ("new", "linked", "repeat")


def _groups(db: Session, user: User) -> list[str]:
    """Namen der aktuell gültigen Doku-Gruppen (keine Klientendaten)."""
    now = utcnow()
    rows = db.execute(
        select(CareGroup.name)
        .join(UserGroupMembership, UserGroupMembership.group_id == CareGroup.id)
        .where(
            UserGroupMembership.user_id == user.id,
            UserGroupMembership.valid_from <= now,
            or_(UserGroupMembership.valid_until.is_(None), UserGroupMembership.valid_until > now),
        )
        .order_by(CareGroup.name)
    ).scalars()
    return list(dict.fromkeys(rows))


def compose_info(
    user: User,
    organization: str | None,
    *,
    groups: list[str],
    kind: str = "new",
) -> tuple[str, str]:
    """Begrüßung ohne Passwort: Adresse, Anmeldename, Rollen, Gruppen (Nr. 48)."""
    url = get_settings().public_url
    ad = user.auth_source == AuthSource.LDAP
    where = f" ({organization})" if organization else ""
    roles = ", ".join(ROLE_LABELS.get(r, r) for r in sorted(user.role_names)) or "noch keine"
    if kind == "linked":
        subject = "VAMIREO.doku: Anmeldung jetzt mit Ihrem Windows-Konto"
        intro = f"Ihr Zugang zu VAMIREO.doku{where} wurde auf Ihr Windows-Konto umgestellt."
    elif kind == "repeat":
        subject = "Ihr Zugang zu VAMIREO.doku"
        intro = f"hier noch einmal die Angaben zu Ihrem Zugang zu VAMIREO.doku{where}."
    else:
        subject = "Ihr Zugang zu VAMIREO.doku"
        intro = f"für Sie wurde ein Zugang zu VAMIREO.doku{where} eingerichtet."
    if ad:
        sign_in = "Ihr Windows-Passwort (wie bei der Anmeldung am PC)"
        how = (
            "Melden Sie sich mit Ihrem Windows-Anmeldenamen und Ihrem Windows-Passwort an. "
            "Ein eigenes Passwort für VAMIREO.doku gibt es nicht."
        )
    else:
        sign_in = "Ihr bisheriges Passwort für VAMIREO.doku"
        how = (
            "Falls Sie Ihr Passwort nicht mehr wissen, wenden Sie sich bitte an Ihre "
            "Administration – aus Sicherheitsgründen steht es nicht in dieser E-Mail."
        )
    lines = [
        f"Guten Tag {user.display_name},",
        "",
        intro,
        "",
        f"  Adresse:       {url or 'erhalten Sie von Ihrer Administration'}",
        f"  Anmeldename:   {user.username}",
        f"  Passwort:      {sign_in}",
        f"  Rollen:        {roles}",
    ]
    if groups:
        lines.append(f"  Gruppen:       {', '.join(groups)}")
    lines += ["", how]
    if not user.role_names:
        lines += [
            "",
            "Für Ihr Konto sind noch keine Rollen vergeben. Sie können sich anmelden, sehen aber "
            "erst Inhalte, wenn die Administration Rollen vergeben hat.",
        ]
    lines += [
        "",
        "Falls Sie diese E-Mail nicht erwartet haben, wenden Sie sich bitte an Ihre "
        "Administration.",
    ]
    return subject, "\n".join(lines)


def send_info(db: Session, user: User, *, kind: str = "new") -> str:
    """Begrüßung ohne Passwort verschicken. Ergebnis wie `send`."""
    if not smtp.enabled():
        return "disabled"
    if not user.email:
        return "no_address"
    subject, body = compose_info(
        user,
        ORG.get(db, ORG.ORG_NAME),
        groups=_groups(db, user),
        kind=kind,
    )
    try:
        smtp.send(user.email, subject, body)
    except smtp.MailError as exc:
        return exc.code
    return "sent"
