"""PDF-Bericht einer Dokumentation (DAT-004, AT-14).

Erzeugt serverseitig mit ReportLab. Der Inhalt stammt aus der bereits berechtigungsgefilterten
Detailansicht – nicht berechtigte Teilnehmer und deren Unterschriften erscheinen nicht.
Jede Seite trägt Organisationslogo, Erstellungszeitpunkt, erzeugenden Benutzer,
Dokument- und Versionskennung.
"""

import io
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape
from zoneinfo import ZoneInfo

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.config import get_settings

ASSETS = Path(__file__).parent / "assets"
NAVY = colors.HexColor("#0b2a5b")
BLUE = colors.HexColor("#0069b4")
GREY = colors.HexColor("#4a4a4a")
LIGHT = colors.HexColor("#c8d3e0")

TYPE_LABELS = {
    "care": "Betreuungsdokumentation",
    "group": "Gruppendokumentation",
    "measure": "Maßnahmennachweis",
    "quick": "Schnelldokumentation",
}
STATUS_LABELS = {"draft": "Entwurf", "final": "Abgeschlossen", "corrected": "Korrigiert"}
ATTENDANCE = {"present": "anwesend", "absent": "abwesend", "excused": "entschuldigt"}
ACK = {
    "not_required": "nicht erforderlich",
    "pending": "ausstehend",
    "acknowledged": "quittiert",
    "refused": "verweigert",
}
ACK_SUMMARY = {"pending": "ausstehend", "partial": "teilweise", "complete": "vollständig"}
CARE_SECTIONS = (
    ("goal", "Betreuungsziel / Förderziel"),
    ("action_taken", "Durchgeführte Maßnahme"),
    ("outcome", "Ergebnis / Reaktion"),
    ("follow_up", "Weiterer Handlungsbedarf"),
)


@dataclass
class ReportContext:
    org_name: str | None
    org_logo: Path | None
    generated_by: str
    generated_at: datetime
    signature_images: dict[str, Path]  # Signatur-ID → Bilddatei


def _local(value: datetime | None) -> str:
    if value is None:
        return "–"
    tz = ZoneInfo(get_settings().timezone_display)
    return value.astimezone(tz).strftime("%d.%m.%Y, %H:%M Uhr")


def _date(value) -> str:
    return value.strftime("%d.%m.%Y") if value else "–"


def _p(text: str | None, style) -> Paragraph:
    """Text sicher setzen (ReportLab-Paragraphs verstehen Markup – deshalb escapen)."""
    safe = escape(text or "–").replace("\n", "<br/>")
    return Paragraph(safe, style)


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "t",
            parent=base["Title"],
            fontSize=17,
            leading=21,
            textColor=NAVY,
            alignment=TA_LEFT,
            spaceAfter=4,
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontSize=12,
            leading=15,
            textColor=NAVY,
            spaceBefore=10,
            spaceAfter=4,
        ),
        "body": ParagraphStyle("b", parent=base["BodyText"], fontSize=9.5, leading=13),
        "small": ParagraphStyle(
            "s", parent=base["BodyText"], fontSize=8, leading=10, textColor=GREY
        ),
        "warn": ParagraphStyle(
            "w",
            parent=base["BodyText"],
            fontSize=10,
            leading=13,
            textColor=colors.HexColor("#b00020"),
            spaceAfter=6,
        ),
        "cell": ParagraphStyle("c", parent=base["BodyText"], fontSize=8.5, leading=11),
        "label": ParagraphStyle(
            "l", parent=base["BodyText"], fontSize=8.5, leading=11, fontName="Helvetica-Bold"
        ),
    }


def _table(rows, widths, header=False):
    table = Table(rows, colWidths=widths, hAlign="LEFT")
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, LIGHT),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6f0f8"))]
    table.setStyle(TableStyle(style))
    return table


def _numbered_canvas(
    ctx: ReportContext, ident: str, draft: bool, module_logo: str = "vamireo-doku.png"
):
    """Canvas, das nach dem Layout „Seite x von y“, Kopf- und Fußzeilen schreibt."""

    class NumberedCanvas(rl_canvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._states = []

        def showPage(self):  # noqa: N802 – ReportLab-API
            self._states.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._states)
            for state in self._states:
                self.__dict__.update(state)
                self._decorate(total)
                super().showPage()
            super().save()

        def _decorate(self, total: int):
            width, height = A4
            self.saveState()
            # Kopf: Organisationslogo links, Modul-Logo rechts
            top = height - 12 * mm
            if ctx.org_logo and ctx.org_logo.is_file():
                img = ImageReader(str(ctx.org_logo))
                iw, ih = img.getSize()
                h = 12 * mm
                self.drawImage(
                    img, 18 * mm, top - h + 2 * mm, width=h * iw / ih, height=h, mask="auto"
                )
            elif ctx.org_name:
                self.setFont("Helvetica-Bold", 10)
                self.setFillColor(NAVY)
                self.drawString(18 * mm, top - 4 * mm, ctx.org_name)
            logo = ImageReader(str(ASSETS / module_logo))
            mw, mh = logo.getSize()
            h = 7 * mm
            self.drawImage(
                logo,
                width - 18 * mm - h * mw / mh,
                top - h + 1 * mm,
                width=h * mw / mh,
                height=h,
            )
            self.setStrokeColor(BLUE)
            self.setLineWidth(1)
            self.line(18 * mm, top - 12 * mm, width - 18 * mm, top - 12 * mm)
            # Fuß: Erstellung, Kennung, Seite
            self.setFont("Helvetica", 7.5)
            self.setFillColor(GREY)
            footer = f"Erstellt am {_local(ctx.generated_at)} von {ctx.generated_by} · {ident}"
            self.drawString(18 * mm, 10 * mm, footer)
            self.drawRightString(width - 18 * mm, 10 * mm, f"Seite {self._pageNumber} von {total}")
            if draft:
                self.setFillColor(colors.Color(0.85, 0.1, 0.1, alpha=0.12))
                self.setFont("Helvetica-Bold", 72)
                self.translate(width / 2, height / 2)
                self.rotate(45)
                self.drawCentredString(0, 0, "ENTWURF")
            self.restoreState()

    return NumberedCanvas


def render(detail, ctx: ReportContext) -> bytes:
    """`detail` ist ein DocDetail (bereits berechtigungsgefiltert)."""
    st = _styles()
    draft = detail.status == "draft"
    version = f"Version {detail.version_no}" if detail.version_no else "nicht abgeschlossen"
    story = []

    title = detail.title or TYPE_LABELS.get(detail.doc_type, "Dokumentation")
    story.append(Paragraph(escape(title), st["title"]))
    story.append(
        _p(
            f"{TYPE_LABELS.get(detail.doc_type, '')} · Status: "
            f"{STATUS_LABELS.get(detail.status, detail.status)} · {version}",
            st["small"],
        )
    )
    if ctx.org_name:
        story.append(_p(ctx.org_name, st["small"]))
    story.append(Spacer(1, 4 * mm))
    if draft:
        story.append(_p("ENTWURF – diese Dokumentation ist noch nicht abgeschlossen.", st["warn"]))
    if detail.backdated_days:
        story.append(
            _p(
                f"Nachträglich erfasst: {detail.backdated_days} Tage nach dem Leistungsdatum.",
                st["warn"],
            )
        )

    meta = [
        (
            "Leistungsdatum",
            _date(detail.service_date)
            + (
                f", {detail.start_time:%H:%M}–{detail.end_time:%H:%M} Uhr"
                if detail.start_time and detail.end_time
                else ""
            ),
        ),
        ("Kategorie", detail.category_name or "–"),
        ("Gruppe", detail.group_name or "–"),
        ("Verfasst von", detail.author_name or "–"),
        ("Erfasst am", _local(detail.created_at)),
        ("Abgeschlossen am", _local(detail.finalized_at)),
    ]
    if detail.involved_staff:
        meta.append(("Beteiligte Mitarbeiter", ", ".join(s.name for s in detail.involved_staff)))
    if detail.involved_persons:
        meta.append(("Beteiligte Personen", detail.involved_persons))
    if detail.doc_type == "measure":
        meta.append(("Verantwortliche", detail.responsible or "–"))
        meta.append(("Unterlagen", detail.materials or "–"))
    story.append(
        _table([[_p(k, st["label"]), _p(v, st["cell"])] for k, v in meta], [45 * mm, 129 * mm])
    )

    # Teilnehmer
    story.append(
        Paragraph("Teilnehmer" if detail.doc_type == "measure" else "Klient(en)", st["h2"])
    )
    if detail.doc_type == "measure":
        rows = [[_p(h, st["label"]) for h in ("Name", "Kundennr.", "Teilnahme", "Quittierung")]]
        rows += [
            [
                _p(p.name, st["cell"]),
                _p(p.customer_number, st["cell"]),
                _p(ATTENDANCE.get(p.attendance or "", "–"), st["cell"]),
                _p(ACK.get(p.ack_status, p.ack_status), st["cell"]),
            ]
            for p in detail.participants
        ]
        story.append(_table(rows, [70 * mm, 30 * mm, 32 * mm, 42 * mm], header=True))
        if detail.ack:
            story.append(
                _p(f"Quittierung insgesamt: {ACK_SUMMARY.get(detail.ack, detail.ack)}", st["small"])
            )
    else:
        story.append(
            _p(
                ", ".join(f"{p.name} ({p.customer_number})" for p in detail.participants),
                st["body"],
            )
        )
    if detail.hidden_participants:
        story.append(
            _p(
                f"+ {detail.hidden_participants} weitere Teilnehmende ohne Berechtigung "
                "des erzeugenden Benutzers (nicht aufgeführt).",
                st["small"],
            )
        )

    # Inhalt
    if detail.doc_type in ("care", "quick"):
        for name, label in CARE_SECTIONS:
            value = getattr(detail, name)
            if value:
                story.append(KeepTogether([Paragraph(label, st["h2"]), _p(value, st["body"])]))
        if detail.content:
            story.append(
                KeepTogether(
                    [Paragraph("Weitere Dokumentation", st["h2"]), _p(detail.content, st["body"])]
                )
            )
    else:
        story.append(
            Paragraph("Beschreibung" if detail.doc_type == "measure" else "Dokumentation", st["h2"])
        )
        story.append(_p(detail.content, st["body"]))

    # Anhänge
    if detail.attachments:
        story.append(Paragraph("Anhänge", st["h2"]))
        rows = [[_p(h, st["label"]) for h in ("Datei", "Größe", "Prüfsumme (SHA-256)")]]
        for a in detail.attachments:
            name = a.filename + (" (nach Abschluss hinzugefügt)" if a.after_final else "")
            rows.append(
                [
                    _p(name, st["cell"]),
                    _p(f"{a.size_bytes / 1024:.0f} KiB", st["cell"]),
                    _p(a.sha256[:16] + "…", st["cell"]),
                ]
            )
        story.append(_table(rows, [100 * mm, 22 * mm, 52 * mm], header=True))

    # Unterschriften
    if not draft:
        story.append(Paragraph("Unterschriften / Quittierung", st["h2"]))
        story.append(
            _p(
                "Elektronisch erfasste Unterschriften – keine qualifizierte elektronische "
                "Signatur. Jede Unterschrift gilt für die angegebene Fassung.",
                st["small"],
            )
        )
        if not detail.signatures:
            story.append(_p("Keine Unterschriften erfasst.", st["body"]))
        for sig in detail.signatures:
            image_path = ctx.signature_images.get(str(sig.id))
            img = (
                Image(str(image_path), width=50 * mm, height=17 * mm, kind="proportional")
                if image_path
                else _p("(Bild nicht verfügbar)", st["small"])
            )
            role = "Klient" if sig.signer_kind == "client" else "Mitarbeiter/in"
            info = _p(
                f"{sig.signer_name} ({role})"
                f"\n{_local(sig.captured_at)} · erfasst von {sig.captured_by_name or '–'}"
                f"\ngilt für Version {sig.version_no}"
                + ("" if sig.current else " – ältere Fassung, danach geändert"),
                st["cell"],
            )
            story.append(KeepTogether(_table([[img, info]], [55 * mm, 119 * mm])))

    # Nachträge und Versionen
    if detail.addenda:
        story.append(Paragraph("Nachträge", st["h2"]))
        for a in detail.addenda:
            story.append(_p(f"{_local(a.created_at)} · {a.author_name or '–'}", st["small"]))
            story.append(_p(a.text, st["body"]))
            story.append(Spacer(1, 2 * mm))
    if detail.versions:
        story.append(Paragraph("Versionen", st["h2"]))
        rows = [
            [_p(h, st["label"]) for h in ("Version", "Art", "Zeitpunkt / Person", "Begründung")]
        ]
        for v in detail.versions:
            rows.append(
                [
                    _p(str(v.version_no), st["cell"]),
                    _p("Abschluss" if v.kind == "final" else "Korrektur", st["cell"]),
                    _p(f"{_local(v.created_at)}\n{v.created_by_name or '–'}", st["cell"]),
                    _p(v.reason or "–", st["cell"]),
                ]
            )
        story.append(_table(rows, [16 * mm, 24 * mm, 54 * mm, 80 * mm], header=True))
        story.append(
            _p(f"Prüfsumme der aktuellen Fassung: {detail.versions[-1].content_hash}", st["small"])
        )

    buffer = io.BytesIO()
    pdf = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=30 * mm,
        bottomMargin=18 * mm,
        title=title,
        author=detail.author_name or "",
        creator="VAMIREO.doku",
        subject=TYPE_LABELS.get(detail.doc_type, ""),
    )
    pdf.build(story, canvasmaker=_numbered_canvas(ctx, f"Dokument {detail.id} · {version}", draft))
    return buffer.getvalue()


# =========================================================================== Verlaufsbericht


@dataclass
class ClientInfo:
    id: str
    name: str
    customer_number: str
    birth_date: object
    department: str | None
    groups: list[str]


def render_client_report(
    client: ClientInfo,
    details: list,
    ctx: ReportContext,
    date_from=None,
    date_to=None,
) -> bytes:
    """Verlaufsbericht je Klient (DAT-004): alle abgeschlossenen, für den erzeugenden Benutzer
    sichtbaren Dokumentationen mit diesem Klienten, chronologisch. Andere Teilnehmer werden
    aus Gründen der Datensparsamkeit nur als Anzahl genannt."""
    st = _styles()
    story = []
    story.append(Paragraph("Verlaufsbericht", st["title"]))
    story.append(_p(f"{client.name} · Kundennummer {client.customer_number}", st["h2"]))
    if date_from or date_to:
        start = _date(date_from) if date_from else "Beginn"
        period = f"{start} bis {_date(date_to) if date_to else 'heute'}"
    else:
        period = "gesamter Zeitraum"
    meta = [
        ("Geburtsdatum", _date(client.birth_date)),
        ("Fachbereich", client.department or "–"),
        ("Gruppen", ", ".join(client.groups) or "–"),
        ("Zeitraum", period),
        ("Einträge", str(len(details))),
    ]
    if ctx.org_name:
        meta.append(("Organisation", ctx.org_name))
    story.append(
        _table([[_p(k, st["label"]), _p(v, st["cell"])] for k, v in meta], [45 * mm, 129 * mm])
    )
    story.append(
        _p(
            f"Enthalten sind abgeschlossene Dokumentationen, auf die {ctx.generated_by} zum "
            "Erstellungszeitpunkt Zugriff hat. Entwürfe sind nicht enthalten. Weitere Teilnehmende "
            "von Gruppendokumentationen und Maßnahmen werden nur als Anzahl genannt.",
            st["small"],
        )
    )

    if not details:
        story.append(Spacer(1, 6 * mm))
        story.append(_p("Im gewählten Zeitraum liegen keine Dokumentationen vor.", st["body"]))
    else:
        story.append(Paragraph("Übersicht", st["h2"]))
        rows = [
            [_p(h, st["label"]) for h in ("Datum", "Art", "Kategorie", "Verfasst von", "Hinweis")]
        ]
        for d in details:
            hint = (
                "Handlungsbedarf"
                if d.follow_up
                else ("korrigiert" if d.status == "corrected" else "")
            )
            rows.append(
                [
                    _p(_date(d.service_date), st["cell"]),
                    _p(d.title or TYPE_LABELS.get(d.doc_type, ""), st["cell"]),
                    _p(d.category_name or "–", st["cell"]),
                    _p(d.author_name or "–", st["cell"]),
                    _p(hint or "–", st["cell"]),
                ]
            )
        story.append(_table(rows, [22 * mm, 52 * mm, 36 * mm, 36 * mm, 28 * mm], header=True))

    for d in details:
        heading = f"{_date(d.service_date)} – {d.title or TYPE_LABELS.get(d.doc_type, '')}"
        info = [
            TYPE_LABELS.get(d.doc_type, ""),
            d.category_name or None,
            f"verfasst von {d.author_name}" if d.author_name else None,
            f"Version {d.version_no}" + (" (korrigiert)" if d.status == "corrected" else ""),
        ]
        if d.start_time and d.end_time:
            info.insert(1, f"{d.start_time:%H:%M}–{d.end_time:%H:%M} Uhr")
        block = [
            Paragraph(escape(heading), st["h2"]),
            _p(" · ".join(i for i in info if i), st["small"]),
        ]
        others = len(d.participants) - 1 + d.hidden_participants
        if others > 0:
            block.append(_p(f"Gemeinsam mit {others} weiteren Teilnehmenden.", st["small"]))
        own = next((p for p in d.participants if str(p.client_id) == client.id), None)
        if d.doc_type == "measure" and own is not None:
            block.append(
                _p(
                    f"Teilnahme: {ATTENDANCE.get(own.attendance or '', '–')} · "
                    f"Quittierung: {ACK.get(own.ack_status, own.ack_status)}",
                    st["cell"],
                )
            )
        if d.involved_staff:
            block.append(
                _p(
                    "Beteiligte Mitarbeiter: " + ", ".join(s.name for s in d.involved_staff),
                    st["cell"],
                )
            )
        if d.involved_persons:
            block.append(_p(f"Beteiligte Personen: {d.involved_persons}", st["cell"]))
        story.append(KeepTogether(block))
        if d.doc_type in ("care", "quick"):
            for name, label in CARE_SECTIONS:
                value = getattr(d, name)
                if value:
                    story.append(_p(f"{label}:", st["label"]))
                    story.append(_p(value, st["body"]))
        if d.content:
            story.append(_p(d.content, st["body"]))
        signed = [s for s in d.signatures if s.current and str(s.client_id) == client.id]
        extras = []
        if signed:
            extras.append(f"Unterschrift des Klienten erfasst am {_local(signed[0].captured_at)}")
        if d.attachments:
            extras.append(
                f"{len(d.attachments)} Anhang/Anhänge: "
                + ", ".join(a.filename for a in d.attachments)
            )
        for a in d.addenda:
            extras.append(f"Nachtrag {_local(a.created_at)} ({a.author_name or '–'}): {a.text}")
        for line in extras:
            story.append(_p(line, st["small"]))
        story.append(Spacer(1, 2 * mm))

    buffer = io.BytesIO()
    pdf = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=30 * mm,
        bottomMargin=18 * mm,
        title=f"Verlaufsbericht {client.customer_number}",
        creator="VAMIREO.doku",
    )
    pdf.build(
        story,
        canvasmaker=_numbered_canvas(
            ctx, f"Verlaufsbericht · Kundennr. {client.customer_number}", False
        ),
    )
    return buffer.getvalue()
