"""Anwenderhandbuch (Nr. 49): als PDF in VAMIREO.doku, Stand passend zur Version."""

import re

from app import __version__
from app.handbook import render
from app.models import Role
from tests import factories as f
from tests.pdfutil import page_count, pdf_text


def test_handbook_states_current_version():
    """Bei jeder neuen Version das Handbuch ergänzen und die Stand-Zeile anpassen."""
    text = render.source_text()
    assert render.stand(text) == __version__, (
        "Handbuch app/handbook/handbuch.md: Stand-Zeile auf die neue Version setzen und die "
        "Neuerungen beschreiben (auch unter „Änderungen an diesem Handbuch“)."
    )
    assert f"**Version {__version__}**" in text.split("## Änderungen an diesem Handbuch")[1]


def test_handbook_pdf_without_login(client, db, make_client):
    """Entscheidung Nr. 49: ohne Anmeldung abrufbar."""
    response = client.get("/api/handbook.pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    f.user(db, "lisa", Role.STAFF)
    http = make_client()
    f.login(http, "lisa")
    assert http.get("/api/handbook.pdf").status_code == 200
    text = pdf_text(response.content)
    for heading in ("Teil A", "Teil B", "Teil C", "Inhalt", "E-Mail-Versand", "VAMIREO.doku"):
        assert heading in text, heading
    assert f"Version {__version__}" in text
    assert page_count(response.content) >= 10


def test_markdown_is_escaped_and_formatted():
    st = render._styles()
    story = render.parse(
        "# T\nStand: Version 1.2.3\n\n## K\n\nText mit **fett** und <script>x</script>.\n", st
    )
    texts = [getattr(p, "text", "") for p in story]
    assert any("<b>fett</b>" in t and "&lt;script&gt;" in t for t in texts)
    assert re.search(r"Kapitel|K", " ".join(texts))


def _referenced_images() -> set[str]:
    return set(re.findall(r"!\[[^\]]*\]\(bilder/([^)]+)\)", render.source_text()))


def test_every_referenced_image_exists():
    """Jedes eingebundene Bildschirmfoto liegt in bilder/ (sonst fehlt es still im PDF)."""
    missing = {name for name in _referenced_images() if not (render.IMAGES / name).is_file()}
    assert not missing, f"Bilder fehlen in app/handbook/bilder/: {sorted(missing)}"


def test_no_unused_images():
    """Keine verwaisten Bilder, z. B. aus der Quelle übernommene Masken anderer Module."""
    files = {p.name for p in render.IMAGES.iterdir() if p.suffix in {".jpg", ".png"}}
    unused = files - _referenced_images()
    assert not unused, f"Nicht eingebundene Bilder in app/handbook/bilder/: {sorted(unused)}"


def test_image_captions_mark_demo_data():
    """Bildschirmfotos aus der Anwendung tragen „(Demodaten)“ in der Unterschrift (CLAUDE.md)."""
    for caption, name in re.findall(r"!\[([^\]]*)\]\(bilder/([^)]+)\)", render.source_text()):
        if name in {"anmeldung.jpg", "vamireo-bedeutung.jpg"}:
            continue  # zeigen keine Personendaten
        assert "(Demodaten)" in caption, name
