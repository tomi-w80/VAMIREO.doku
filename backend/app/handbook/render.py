"""Handbuch als PDF – aus `handbuch.md` (Nr. 49).

Unterstützt eine bewusst kleine Markdown-Auswahl: `#` Teil (neue Seite), `##` Kapitel, `###`
Abschnitt, Absätze, Aufzählungen (`-`, eingerückt `  -`), nummerierte Listen (`1.`), Hinweise
(`>`), einfache Tabellen sowie **fett** und `Code`. Alles wird maskiert – kein HTML aus der Quelle.
"""

import io
import re
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.doctemplate import BaseDocTemplate, Frame, PageTemplate
from reportlab.platypus.tableofcontents import TableOfContents

from app import __version__
from app.reports.pdf import ASSETS, BLUE, GREY, LIGHT, NAVY

SOURCE = Path(__file__).with_name("handbuch.md")
#: Bildschirmfotos – nur synthetische Demodaten (tools/handbuch-bilder.cjs)
IMAGES = Path(__file__).with_name("bilder")
IMAGE_RE = re.compile(r"^!\[(?P<caption>[^\]]*)\]\((?P<path>[^)\s]+)\)$")
MAX_W, MAX_H = 170 * mm, 112 * mm
LOGO = ASSETS / "vamireo-doku.png"


def source_text() -> str:
    return SOURCE.read_text(encoding="utf-8")


def stand(text: str) -> str | None:
    """Versionsangabe aus der Zeile „Stand: Version x.y.z …“."""
    match = re.search(r"^Stand: Version (\d+\.\d+\.\d+)", text, re.M)
    return match.group(1) if match else None


def _inline(text: str) -> str:
    """Maskieren, dann **fett** und `Code` als ReportLab-Markup."""
    safe = escape(text)
    safe = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", safe)
    safe = re.sub(r"`(.+?)`", r'<font face="Courier">\1</font>', safe)
    safe = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", safe)
    return safe


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=base["BodyText"], fontSize=10, leading=14, spaceAfter=5)
    return {
        "body": body,
        "part": ParagraphStyle(
            "part",
            parent=base["Title"],
            fontSize=22,
            leading=27,
            textColor=NAVY,
            alignment=0,
            spaceBefore=10,
            spaceAfter=12,
        ),
        "h2": ParagraphStyle(
            "h2",
            parent=base["Heading2"],
            fontSize=14,
            leading=18,
            textColor=NAVY,
            spaceBefore=12,
            spaceAfter=5,
        ),
        "h3": ParagraphStyle(
            "h3",
            parent=base["Heading3"],
            fontSize=11.5,
            leading=15,
            textColor=BLUE,
            spaceBefore=8,
            spaceAfter=3,
        ),
        "bullet": ParagraphStyle(
            "bullet", parent=body, leftIndent=14, bulletIndent=4, spaceAfter=3
        ),
        "bullet2": ParagraphStyle(
            "bullet2", parent=body, leftIndent=28, bulletIndent=18, spaceAfter=2
        ),
        "note": ParagraphStyle("note", parent=body, fontSize=9.5, leading=13, spaceAfter=0),
        "cell": ParagraphStyle("cell", parent=body, fontSize=9, leading=12, spaceAfter=0),
        "small": ParagraphStyle("small", parent=body, fontSize=9, leading=12, textColor=GREY),
        "toc1": ParagraphStyle(
            "toc1",
            parent=body,
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=12.5,
            spaceBefore=2,
            spaceAfter=0,
        ),
        "toc2": ParagraphStyle(
            "toc2",
            parent=body,
            fontSize=9.5,
            leading=11,
            leftIndent=14,
            spaceBefore=0,
            spaceAfter=0,
        ),
    }


class _Doc(BaseDocTemplate):
    def __init__(self, buf, org: str | None, version: str) -> None:
        super().__init__(
            buf,
            pagesize=A4,
            leftMargin=20 * mm,
            rightMargin=20 * mm,
            topMargin=22 * mm,
            bottomMargin=20 * mm,
            title="VAMIREO.doku – Handbuch",
            author=org or "VAMIREO.doku",
            creator="VAMIREO.doku",
        )
        self.org, self.version = org, version
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="f")
        self.addPageTemplates(
            [
                PageTemplate("title", frames=[frame]),
                PageTemplate("page", frames=[frame], onPage=self._decorate),
            ]
        )

    def _decorate(self, canvas, doc) -> None:  # noqa: ANN001
        width, height = A4
        canvas.saveState()
        canvas.setStrokeColor(LIGHT)
        canvas.setLineWidth(0.6)
        canvas.line(20 * mm, height - 14 * mm, width - 20 * mm, height - 14 * mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(GREY)
        canvas.drawString(20 * mm, height - 12 * mm, "VAMIREO.doku – Handbuch")
        canvas.drawRightString(width - 20 * mm, height - 12 * mm, f"Version {self.version}")
        canvas.drawString(20 * mm, 11 * mm, self.org or "")
        canvas.drawRightString(width - 20 * mm, 11 * mm, f"Seite {doc.page}")
        canvas.restoreState()

    def afterFlowable(self, flowable) -> None:  # noqa: N802, ANN001 – ReportLab-API
        """Kapitel ins Inhaltsverzeichnis eintragen."""
        level = getattr(flowable, "toc_level", None)
        if level is not None:
            self.notify("TOCEntry", (level, flowable.getPlainText(), self.page))


def _heading(text: str, style: ParagraphStyle, level: int | None) -> Paragraph:
    para = Paragraph(_inline(text), style)
    para.toc_level = level
    return para


def _table(lines: list[str], st: dict) -> Table:
    rows = []
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        rows.append(cells)
    data = [
        [Paragraph(("<b>%s</b>" if i == 0 else "%s") % _inline(c), st["cell"]) for c in row]
        for i, row in enumerate(rows)
    ]
    widths = {3: [45 * mm, 18 * mm, 107 * mm]}.get(len(rows[0]))
    table = Table(data, colWidths=widths, hAlign="LEFT", repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6f0f8")),
                ("LINEBELOW", (0, 0), (-1, -1), 0.3, LIGHT),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _picture(caption: str, rel: str, st: dict) -> KeepTogether:
    """Bild aus `bilder/`, auf Seitenbreite skaliert, mit Unterschrift."""
    from reportlab.lib.utils import ImageReader

    path = (SOURCE.parent / rel).resolve()
    if path.parent != IMAGES.resolve() or not path.is_file():
        raise ValueError(f"Handbuch-Bild nicht gefunden: {rel}")
    iw, ih = ImageReader(str(path)).getSize()
    scale = min(MAX_W / iw, MAX_H / ih)
    image = Image(str(path), width=iw * scale, height=ih * scale, hAlign="LEFT")
    frame = Table([[image]], hAlign="LEFT")
    frame.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.5, LIGHT),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    parts = [Spacer(1, 3), frame]
    if caption:
        parts.append(Paragraph(f"<i>{_inline(caption)}</i>", st["small"]))
    parts.append(Spacer(1, 6))
    return KeepTogether(parts)


def _note(lines: list[str], st: dict) -> Table:
    text = " ".join(line.lstrip("> ").strip() for line in lines)
    box = Table([[Paragraph(_inline(text), st["note"])]], colWidths=[170 * mm])
    box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eef5fb")),
                ("LINEBEFORE", (0, 0), (0, -1), 3, BLUE),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return box


def parse(text: str, st: dict) -> list:  # noqa: C901, PLR0912
    """Markdown-Auswahl → Flowables. Die erste Überschrift und die Stand-Zeile bilden die
    Titelseite und werden hier übersprungen."""
    story: list = []
    lines = text.splitlines()
    i, first_part = 0, True
    para: list[str] = []

    def flush() -> None:
        if para:
            story.append(Paragraph(_inline(" ".join(para)), st["body"]))
            para.clear()

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if i == 0 and stripped.startswith("# "):
            i += 1
            continue
        if stripped.startswith("Stand: Version"):
            i += 1
            continue
        if not stripped:
            flush()
            i += 1
            continue
        picture = IMAGE_RE.match(stripped)
        if picture:
            flush()
            story.append(_picture(picture["caption"], picture["path"], st))
            i += 1
            continue
        if stripped.startswith("# "):
            flush()
            if not first_part:
                story.append(PageBreak())
            first_part = False
            story.append(_heading(stripped[2:], st["part"], 0))
        elif stripped.startswith("## "):
            flush()
            story.append(_heading(stripped[3:], st["h2"], 1))
        elif stripped.startswith("### "):
            flush()
            story.append(_heading(stripped[4:], st["h3"], None))
        elif stripped.startswith(">"):
            flush()
            block = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                block.append(lines[i].strip())
                i += 1
            note = _note(block, st)
            # Hinweis nie allein auf eine neue Seite: mit dem vorherigen Element zusammenhalten
            if story and not isinstance(story[-1], PageBreak):
                story.append(KeepTogether([story.pop(), Spacer(1, 3), note]))
            else:
                story.append(note)
            story.append(Spacer(1, 4))
            continue
        elif stripped.startswith("|"):
            flush()
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i])
                i += 1
            story += [_table(block, st), Spacer(1, 4)]
            continue
        elif re.match(r"^(\s*)(-|\d+\.)\s", line):
            flush()
            indent = len(line) - len(line.lstrip())
            marker, rest = line.strip().split(" ", 1)
            item = [rest]
            i += 1
            # Fortsetzungszeilen (eingerückt, kein neuer Punkt)
            while (
                i < len(lines)
                and lines[i].strip()
                and lines[i].startswith(" " * (indent + 2))
                and not re.match(r"^\s*(-|\d+\.)\s", lines[i])
            ):
                item.append(lines[i].strip())
                i += 1
            bullet = "•" if marker == "-" else marker
            style = st["bullet2"] if indent >= 2 else st["bullet"]
            story.append(Paragraph(_inline(" ".join(item)), style, bulletText=bullet))
            continue
        else:
            para.append(stripped)
        i += 1
    flush()
    return story


def _title_page(st: dict, org: str | None, version: str, created: str) -> list:
    story: list = [Spacer(1, 45 * mm)]
    if LOGO.is_file():
        story.append(Image(str(LOGO), width=90 * mm, height=90 * mm * 155 / 720, hAlign="LEFT"))
        story.append(Spacer(1, 14 * mm))
    story += [
        Paragraph("Handbuch für Anwenderinnen und Anwender", st["part"]),
        Paragraph(f"Version {escape(version)}", st["h2"]),
    ]
    if org:
        story.append(Paragraph(escape(org), st["body"]))
    story += [
        Spacer(1, 70 * mm),
        Paragraph(
            f"Erstellt am {escape(created)} aus der installierten Version. Das Handbuch wird mit "
            "jeder neuen Version ergänzt – die aktuelle Fassung gibt es jederzeit in VAMIREO.doku "
            "unter „Handbuch“, auch ohne Anmeldung. Alle Bildschirmfotos zeigen erfundene "
            "Demodaten.",
            st["small"],
        ),
    ]
    return story


@lru_cache(maxsize=8)
def _render(org: str | None, version: str, created: str) -> bytes:
    st = _styles()
    toc = TableOfContents()
    toc.levelStyles = [st["toc1"], st["toc2"]]
    story = _title_page(st, org, version, created)
    story += [
        _NextTemplate("page"),
        PageBreak(),
        Paragraph("Inhalt", st["part"]),
        toc,
        PageBreak(),
    ]
    story += parse(source_text(), st)
    buf = io.BytesIO()
    _Doc(buf, org, version).multiBuild(story)
    return buf.getvalue()


def render(org: str | None) -> bytes:
    created = datetime.now(UTC).strftime("%d.%m.%Y")
    return _render(org, stand(source_text()) or __version__, created)


class _NextTemplate(KeepTogether):
    """Schaltet ab der nächsten Seite auf die Vorlage mit Kopf- und Fußzeile um."""

    def __init__(self, name: str) -> None:
        from reportlab.platypus.doctemplate import NextPageTemplate

        super().__init__([NextPageTemplate(name)])
