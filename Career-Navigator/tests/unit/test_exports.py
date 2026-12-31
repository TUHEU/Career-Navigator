import io
import zipfile

import pytest

from backend.ai import exports

pytestmark = pytest.mark.unit
DATA = {"name": "Amina Tchoumi", "email": "a@b.co", "phone": "+237 600", "location": "Yaoundé", "headline": "Full-stack developer", "summary": "Builder of useful products.",
        "skills": ["Python", "React"], "experience": [{"title": "Intern", "company": "Camtech", "start": "2025", "end": "2025", "current": False, "bullets": ["Built a dashboard.", "Fixed 20 bugs."]}],
        "education": [{"school": "ICT University", "degree": "Bachelor", "field": "CS", "start": "2023", "end": "2026", "details": ""}], "projects": [{"title": "GlobeTrotter", "description": "Travel app"}],
        "languages": [{"name": "French", "level": "Native"}], "certifications": ["Meta Front-End"], "links": {"github": "https://github.com/x"}}


def test_ten_templates_with_valid_specs():
    assert len(exports.TEMPLATES) == 10
    for t in exports.TEMPLATES.values():
        assert exports.ACCENT_RE.match(t["accent"]) and t["font"] in exports.FONTS
        assert t["layout"] in {"single", "centered", "banner", "sidebar", "sidebar-light", "timeline"} and t["best_for"]


def test_resolve_overrides_and_ignores_invalid_values():
    assert exports.resolve("modern", "#ff0000", "mono")["accent"] == "#ff0000"
    assert exports.resolve("modern", "red", "wingdings")["accent"] == exports.TEMPLATES["modern"]["accent"]
    assert exports.resolve("does-not-exist")["layout"] == exports.TEMPLATES["classic"]["layout"]


@pytest.mark.parametrize("template", sorted(exports.TEMPLATES))
def test_every_template_renders_a_pdf(template):
    pdf = exports.to_pdf(DATA, template)
    assert pdf[:4] == b"%PDF" and len(pdf) > 1500


def test_pdf_with_photo_and_custom_style(png):
    import base64
    data = {**DATA, "photo": "data:image/png;base64," + base64.b64encode(png).decode()}
    plain, with_photo = exports.to_pdf(data, "modern"), exports.to_pdf(data, "modern", "#e11d48", "serif", True)
    assert with_photo[:4] == b"%PDF" and len(with_photo) > len(plain)


def test_photo_helper_rejects_garbage():
    assert exports._photo_png("data:image/png;base64,@@@") is None and exports._photo_png("nonsense") is None


def test_docx_is_a_valid_word_file_containing_the_content():
    raw = exports.to_docx(DATA, "bold")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        xml = z.read("word/document.xml").decode()
    assert "Amina Tchoumi" in xml and "Built a dashboard." in xml and "ICT University" in xml


def test_text_export_has_all_sections():
    txt = exports.to_text(DATA)
    for needle in ("AMINA TCHOUMI", "SUMMARY", "SKILLS", "EXPERIENCE", "EDUCATION", "PROJECTS", "LANGUAGES", "CERTIFICATIONS", "Built a dashboard."):
        assert needle in txt


def test_exports_handle_an_almost_empty_cv():
    minimal = {"name": "Only Name"}
    for t in exports.TEMPLATES:
        assert exports.to_pdf(minimal, t)[:4] == b"%PDF"
    assert exports.to_docx(minimal)[:2] == b"PK" and "ONLY NAME" in exports.to_text(minimal)
