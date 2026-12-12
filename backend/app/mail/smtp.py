"""Versand über den Mailserver der Einrichtung (SMTP) – ADR 0008.

- Standardmäßig aus (`LH_MAIL=disabled`): dann baut VAMIREO keine Verbindung auf (TECH-006).
- Zugangsdaten nur aus der Umgebung (`LH_SMTP_*`), nie aus dem Repository (TECH-003).
- Verschickt werden nur Betriebshinweise (z. B. neue Version) – keine Klientendaten.
- Logs enthalten keine Adressen und keine Inhalte (SEC-003).
"""

import smtplib
import socket
import ssl
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from app.core.config import get_settings

#: Transport ``LH_MAIL=memory`` (nur Tests): zugestellte Nachrichten und vorgegebene Fehler
MEMORY_OUTBOX: list[EmailMessage] = []
MEMORY_FAILURES: list[str] = []

#: Fehler, nach denen ein erneuter Versuch sinnvoll ist (PRJ-MAIL-09)
TRANSIENT = frozenset({"timeout", "refused", "unreachable", "dns", "disconnected", "smtp_temp"})


class MailError(Exception):
    """Versand fehlgeschlagen; `code` ist für Protokolle bestimmt (ohne Adressen/Inhalte)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def enabled() -> bool:
    return get_settings().mail != "disabled"


def send(
    to: str,
    subject: str,
    body: str,
    *,
    attachments: list[tuple[str, str, bytes]] | None = None,
    automatic: bool = True,
    message_id: str | None = None,
) -> None:
    """`attachments`: (Dateiname, MIME-Typ, Inhalt). `automatic=False` für Nachrichten, die eine
    Person ausgelöst hat (z. B. Bestellung an den Lieferanten) – Antworten sind erwünscht."""
    settings = get_settings()
    if settings.mail == "disabled":
        raise MailError("disabled")
    message = EmailMessage()
    message["From"] = settings.mail_from
    message["To"] = to
    message["Subject"] = subject
    message["Date"] = formatdate(localtime=True)
    domain = settings.mail_from.rsplit("@", 1)[-1].strip(">") or "vamireo.invalid"
    # Stabile Kennung, wenn der Aufruf eine vorgibt (Versandaufträge, ADR 0012 Nr. 9)
    message["Message-ID"] = f"<{message_id}@{domain}>" if message_id else make_msgid(domain=domain)
    if automatic:
        message["Auto-Submitted"] = "auto-generated"  # Abwesenheitsnotizen nicht beantworten
    message.set_content(body)
    for filename, content_type, data in attachments or ():
        maintype, _, subtype = content_type.partition("/")
        message.add_attachment(data, maintype=maintype, subtype=subtype, filename=filename)

    if settings.mail == "memory":
        if MEMORY_FAILURES:
            raise MailError(MEMORY_FAILURES.pop(0))
        MEMORY_OUTBOX.append(message)
        return

    host, port, timeout = settings.smtp_host, settings.smtp_port, settings.smtp_timeout_s
    context = _tls_context(settings.smtp_tls_verify)
    tls_name = settings.smtp_tls_name or host
    try:
        if settings.smtp_security == "ssl":
            server: smtplib.SMTP = _SMTPSSL(host, port, timeout, context, tls_name)
        else:
            server = smtplib.SMTP(host, port, timeout=timeout)
        with server:
            if settings.smtp_security == "starttls":
                # Das Zertifikat wird gegen diesen Namen geprüft (nicht gegen eine IP-Adresse)
                server._host = tls_name
                server.starttls(context=context)
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
    except smtplib.SMTPAuthenticationError:
        raise MailError("auth") from None
    except smtplib.SMTPRecipientsRefused as exc:
        codes = [code for code, _ in exc.recipients.values()]
        temporary = bool(codes) and all(_temporary(code) for code in codes)
        raise MailError("smtp_temp" if temporary else "recipient_refused") from None
    except smtplib.SMTPSenderRefused as exc:
        raise MailError("smtp_temp" if _temporary(exc.smtp_code) else "sender_refused") from None
    except smtplib.SMTPNotSupportedError:
        raise MailError("not_supported") from None
    except smtplib.SMTPServerDisconnected:
        raise MailError("disconnected") from None
    except smtplib.SMTPResponseException as exc:
        raise MailError("smtp_temp" if _temporary(exc.smtp_code) else "smtp") from None
    except smtplib.SMTPException:
        raise MailError("smtp") from None
    except ssl.SSLCertVerificationError:
        raise MailError("tls_cert") from None
    except ssl.SSLError:
        raise MailError("tls") from None
    except TimeoutError:
        raise MailError("timeout") from None
    except ConnectionRefusedError:
        raise MailError("refused") from None
    except socket.gaierror:
        raise MailError("dns") from None
    except OSError:
        raise MailError("unreachable") from None


def _temporary(code: int) -> bool:
    """SMTP-Antworten 4xx sind vorübergehend (RFC 5321)."""
    return 400 <= code < 500


def _tls_context(verify: bool) -> ssl.SSLContext:
    context = ssl.create_default_context()
    if not verify:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return context


class _SMTPSSL(smtplib.SMTP_SSL):
    """SMTP über SSL, bei dem der geprüfte Zertifikatsname vom Verbindungsziel abweichen darf."""

    def __init__(self, host, port, timeout, context, tls_name):
        self._tls_name = tls_name
        super().__init__(host, port, timeout=timeout, context=context)

    def _get_socket(self, host, port, timeout):
        sock = socket.create_connection((host, port), timeout)
        return self.context.wrap_socket(sock, server_hostname=self._tls_name)


#: Verständliche Meldungen zu den Fehlercodes (ohne Adressen, Namen oder Zugangsdaten)
REASONS = {
    "disabled": "Der E-Mail-Versand ist ausgeschaltet (LH_MAIL).",
    "auth": "Der Mailserver hat die Anmeldung abgelehnt (Benutzername oder Passwort).",
    "recipient_refused": "Der Mailserver hat die Empfängeradresse abgelehnt.",
    "sender_refused": "Der Mailserver hat die Absenderadresse (LH_MAIL_FROM) abgelehnt. "
    "Viele Mailserver erlauben nur die Adresse des angemeldeten Postfachs.",
    "not_supported": "Der Mailserver unterstützt die gewählte Verschlüsselung oder Anmeldung "
    "nicht (LH_SMTP_SECURITY und Port prüfen).",
    "disconnected": "Der Mailserver hat die Verbindung beendet (Port und LH_SMTP_SECURITY "
    "prüfen: 587 mit starttls, 465 mit ssl).",
    "tls_cert": "Die Verbindung steht, aber das Zertifikat des Mailservers passt nicht zu "
    "LH_SMTP_HOST. Bitte den Namen aus dem Zertifikat als LH_SMTP_TLS_NAME eintragen oder "
    "als LH_SMTP_HOST verwenden.",
    "tls": "Die verschlüsselte Verbindung zum Mailserver kam nicht zustande (Port und "
    "LH_SMTP_SECURITY prüfen).",
    "timeout": "Der Mailserver antwortet nicht (Zeitüberschreitung) – Adresse, Port und "
    "Firewall prüfen.",
    "refused": "Der Mailserver nimmt auf diesem Port keine Verbindung an.",
    "dns": "Der Name des Mailservers (LH_SMTP_HOST) lässt sich nicht auflösen.",
    "unreachable": "Der Mailserver ist nicht erreichbar.",
    "smtp_temp": "Der Mailserver hat die Nachricht vorübergehend abgelehnt (SMTP 4xx).",
}


def reason(code: str) -> str:
    return REASONS.get(code, "Der Mailserver hat die Nachricht nicht angenommen.")
