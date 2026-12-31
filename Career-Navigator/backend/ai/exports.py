"""Resume export: PDF (6 templates), Word (.docx) and plain text."""
from __future__ import annotations

import io
from typing import Any

TEMPLATES = {
    "classic": {"name": "Classic", "layout": "single", "accent": "#1f2937", "font": "serif", "best_for": "Traditional employers, banks, administration", "photo": False},
    "modern": {"name": "Modern", "layout": "sidebar", "accent": "#0891b2", "font": "sans", "best_for": "Tech, startups, design-aware teams", "photo": True},
    "minimal": {"name": "Minimal", "layout": "single", "accent": "#111111", "font": "sans", "best_for": "Clean, ATS-friendly applications", "photo": False},
    "creative": {"name": "Creative", "layout": "sidebar", "accent": "#7c3aed", "font": "sans", "best_for": "Design, marketing, media", "photo": True},
    "professional": {"name": "Professional", "layout": "banner", "accent": "#1d4ed8", "font": "sans", "best_for": "Corporate roles, consulting, sales", "photo": True},
    "executive": {"name": "Executive", "layout": "centered", "accent": "#0f172a", "font": "serif", "best_for": "Senior and management positions", "photo": False},
    "elegant": {"name": "Elegant", "layout": "centered", "accent": "#9a6b2f", "font": "serif", "best_for": "Law, luxury, hospitality, communication", "photo": False},
    "compact": {"name": "Compact", "layout": "sidebar-light", "accent": "#0f766e", "font": "sans", "best_for": "Lots of content on a single page", "photo": True},
    "bold": {"name": "Bold", "layout": "banner", "accent": "#be123c", "font": "sans", "best_for": "Standing out: events, startups, creative tech", "photo": True},
    "timeline": {"name": "Timeline", "layout": "timeline", "accent": "#0e7490", "font": "sans", "best_for": "Career stories with clear progression", "photo": False},
}
FONTS = {"sans": ("Helvetica", "Helvetica-Bold"), "serif": ("Times-Roman", "Times-Bold"), "mono": ("Courier", "Courier-Bold")}
ACCENT_RE = __import__("re").compile(r"^#[0-9a-fA-F]{6}$")


def resolve(template: str, accent: str | None = None, font: str | None = None) -> dict:
    spec = dict(TEMPLATES.get(template, TEMPLATES["classic"]))
    if accent and ACCENT_RE.match(accent):
        spec["accent"] = accent
    if font in FONTS:
        spec["font"] = font
    return spec


def _photo_png(data_url: str, size: int = 240) -> bytes | None:
    """Square-crop a data: URL image into a circular PNG (for the PDF/Word exports)."""
    try:
        import base64
        from PIL import Image, ImageDraw
        raw = base64.b64decode(data_url.split(",", 1)[1])
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        w, h = im.size; side = min(w, h)
        im = im.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2)).resize((size, size))
        mask = Image.new("L", (size, size), 0); ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
        out = Image.new("RGBA", (size, size)); out.paste(im, (0, 0), mask)
        buf = io.BytesIO(); out.save(buf, "PNG"); return buf.getvalue()
    except Exception:
        return None


def _period(e: dict) -> str:
    a, b = str(e.get("start", "") or ""), "Present" if e.get("current") else str(e.get("end", "") or "")
    return " – ".join(x for x in (a, b) if x)


def to_text(d: dict[str, Any]) -> str:
    lines = [d.get("name", "").upper(), d.get("headline", ""), " | ".join(x for x in (d.get("email"), d.get("phone"), d.get("location")) if x), ""]
    if d.get("summary"):
        lines += ["SUMMARY", d["summary"], ""]
    if d.get("skills"):
        lines += ["SKILLS", ", ".join(d["skills"]), ""]
    if d.get("experience"):
        lines.append("EXPERIENCE")
        for e in d["experience"]:
            lines.append(f"{e.get('title', '')} — {e.get('company', '')} ({_period(e)})")
            lines += [f"  • {b}" for b in e.get("bullets", [])]
        lines.append("")
    if d.get("education"):
        lines.append("EDUCATION")
        for e in d["education"]:
            lines.append(f"{e.get('degree', '')} {e.get('field', '')} — {e.get('school', '')} ({_period(e)})")
            if e.get("details"):
                lines.append("  " + e["details"])
        lines.append("")
    if d.get("projects"):
        lines.append("PROJECTS")
        for p in d["projects"]:
            lines.append(f"{p.get('title', '')}: {p.get('description', '')} {p.get('url', '')}".strip())
        lines.append("")
    if d.get("languages"):
        lines += ["LANGUAGES", ", ".join(f"{l.get('name')} ({l.get('level')})" for l in d["languages"]), ""]
    if d.get("certifications"):
        lines += ["CERTIFICATIONS"] + [f"• {c}" for c in d["certifications"]]
    return "\n".join(lines).strip() + "\n"


def to_docx(d: dict[str, Any], template: str = "classic", accent: str | None = None, font: str | None = None, photo: bool = False) -> bytes:
    from docx import Document
    from docx.shared import Pt, RGBColor
    spec = resolve(template, accent, font)
    rgb = RGBColor.from_string(spec["accent"].lstrip("#").upper())
    doc = Document()
    for s in doc.sections:
        s.left_margin = s.right_margin = Pt(46); s.top_margin = s.bottom_margin = Pt(42)
    doc.styles["Normal"].font.name = {"sans": "Calibri", "serif": "Georgia", "mono": "Consolas"}[spec["font"]]; doc.styles["Normal"].font.size = Pt(10.5)
    if photo and d.get("photo"):
        png = _photo_png(d["photo"], 200)
        if png:
            from docx.shared import Cm
            doc.add_picture(io.BytesIO(png), width=Cm(2.6))
    h = doc.add_paragraph(); r = h.add_run(d.get("name", "")); r.bold = True; r.font.size = Pt(24); r.font.color.rgb = rgb
    if d.get("headline"):
        doc.add_paragraph(d["headline"]).runs[0].font.size = Pt(12)
    contact = " | ".join(x for x in (d.get("email"), d.get("phone"), d.get("location")) if x)
    if contact:
        doc.add_paragraph(contact)

    def heading(t):
        p = doc.add_paragraph(); run = p.add_run(t.upper()); run.bold = True; run.font.size = Pt(11); run.font.color.rgb = rgb
    if d.get("summary"):
        heading("Summary"); doc.add_paragraph(d["summary"])
    if d.get("skills"):
        heading("Skills"); doc.add_paragraph(", ".join(d["skills"]))
    if d.get("experience"):
        heading("Experience")
        for e in d["experience"]:
            p = doc.add_paragraph(); rr = p.add_run(f"{e.get('title', '')} — {e.get('company', '')}"); rr.bold = True
            p.add_run(f"   {_period(e)}")
            for b in e.get("bullets", []):
                doc.add_paragraph(b, style="List Bullet")
    if d.get("education"):
        heading("Education")
        for e in d["education"]:
            p = doc.add_paragraph(); rr = p.add_run(f"{e.get('degree', '')} {e.get('field', '')}".strip()); rr.bold = True
            p.add_run(f" — {e.get('school', '')}   {_period(e)}")
            if e.get("details"):
                doc.add_paragraph(e["details"])
    if d.get("projects"):
        heading("Projects")
        for pr in d["projects"]:
            p = doc.add_paragraph(); p.add_run(pr.get("title", "")).bold = True; p.add_run(f" — {pr.get('description', '')} {pr.get('url', '')}")
    if d.get("languages"):
        heading("Languages"); doc.add_paragraph(", ".join(f"{l.get('name')} ({l.get('level')})" for l in d["languages"]))
    if d.get("certifications"):
        heading("Certifications")
        for c in d["certifications"]:
            doc.add_paragraph(c, style="List Bullet")
    buf = io.BytesIO(); doc.save(buf)
    return buf.getvalue()


def to_pdf(d: dict[str, Any], template: str = "classic", accent: str | None = None, font: str | None = None, photo: bool = False) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import HRFlowable, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape as esc

    spec = resolve(template, accent, font)
    layout = spec["layout"]
    ac = colors.HexColor(spec["accent"])
    F, FB = FONTS[spec["font"]]
    grey = colors.HexColor("#64748b")
    pic = _photo_png(d["photo"]) if (photo and d.get("photo")) else None

    def S(name, **kw):
        base = dict(fontName=F, fontSize=9.6, leading=13)
        base.update(kw)
        return ParagraphStyle(name, **base)
    st = {
        "name": S("n", fontName=FB, fontSize=24, leading=28, textColor=ac), "head": S("h", fontSize=12, leading=15, textColor=grey),
        "sec": S("s", fontName=FB, fontSize=10.5, leading=14, textColor=ac, spaceBefore=10, spaceAfter=3), "body": S("b"), "bul": S("bu", leftIndent=11, bulletIndent=2),
        "muted": S("m", fontSize=9, leading=12, textColor=grey), "side": S("sd", fontSize=9, leading=12.5, textColor=colors.white),
        "sidehead": S("sh", fontName=FB, fontSize=10, leading=14, textColor=colors.white, spaceBefore=8, spaceAfter=3),
        "lside": S("ls", fontSize=9, leading=12.5, textColor=colors.HexColor("#1f2937")), "lsidehead": S("lsh", fontName=FB, fontSize=10, leading=14, textColor=ac, spaceBefore=8, spaceAfter=3),
        "cname": S("cn", fontName=FB, fontSize=24, leading=28, textColor=ac, alignment=TA_CENTER), "chead": S("ch", fontSize=12, leading=15, textColor=grey, alignment=TA_CENTER),
        "cmuted": S("cm", fontSize=9, leading=12, textColor=grey, alignment=TA_CENTER), "bname": S("bn", fontName=FB, fontSize=24, leading=28, textColor=colors.white),
        "bhead": S("bh", fontSize=12, leading=15, textColor=colors.white), "bmuted": S("bm", fontSize=9, leading=12, textColor=colors.white),
    }
    P = lambda t, s="body": Paragraph(esc(str(t)), st[s])
    period = lambda e: _period(e)

    def experience(timeline=False) -> list:
        out: list = []
        for e in d.get("experience", []):
            title = Paragraph(f"<b>{esc(e.get('title', ''))}</b> — {esc(e.get('company', ''))}", st["body"])
            bullets = [Paragraph(esc(b), st["bul"], bulletText="•") for b in e.get("bullets", [])]
            if timeline:
                t = Table([[Paragraph(f"<font color='{spec['accent']}'><b>{esc(period(e))}</b></font>", st["muted"]), [title, *bullets]]], colWidths=[34 * mm, 134 * mm])
                t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEAFTER", (0, 0), (0, 0), 1.4, ac), ("RIGHTPADDING", (0, 0), (0, 0), 8), ("LEFTPADDING", (1, 0), (1, 0), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
                out.append(t)
            else:
                out.append(Paragraph(f"<b>{esc(e.get('title', ''))}</b> — {esc(e.get('company', ''))} <font color='#64748b'>· {esc(period(e))}</font>", st["body"]))
                out += bullets + [Spacer(1, 4)]
        return out

    def main_blocks(timeline=False, sec_style="sec") -> list:
        out: list = []
        if d.get("summary"):
            out += [P("PROFILE", sec_style), P(d["summary"])]
        if d.get("experience"):
            out += [P("EXPERIENCE", sec_style)] + experience(timeline)
        if d.get("education"):
            out.append(P("EDUCATION", sec_style))
            for e in d["education"]:
                out.append(Paragraph(f"<b>{esc((e.get('degree', '') + ' ' + e.get('field', '')).strip())}</b> — {esc(e.get('school', ''))} <font color='#64748b'>· {esc(period(e))}</font>", st["body"]))
                if e.get("details"):
                    out.append(P(e["details"], "muted"))
        if d.get("projects"):
            out.append(P("PROJECTS", sec_style))
            for pr in d["projects"]:
                out.append(Paragraph(f"<b>{esc(pr.get('title', ''))}</b> — {esc(pr.get('description', ''))} <font color='#64748b'>{esc(pr.get('url', ''))}</font>", st["body"]))
        return out

    def tail_blocks() -> list:
        out: list = []
        if d.get("skills"):
            out += [P("SKILLS", "sec"), P(", ".join(d["skills"]))]
        if d.get("languages"):
            out += [P("LANGUAGES", "sec"), P(", ".join(f"{l.get('name')} ({l.get('level')})" for l in d["languages"]))]
        if d.get("certifications"):
            out += [P("CERTIFICATIONS", "sec")] + [Paragraph(esc(c), st["bul"], bulletText="•") for c in d["certifications"]]
        return out

    contact = "  ·  ".join(x for x in (d.get("email"), d.get("phone"), d.get("location")) if x)
    links = "  ·  ".join(v for v in (d.get("links") or {}).values() if v)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=14 * mm, title=f"{d.get('name', 'Resume')} — CV", author=d.get("name", ""))
    story: list = []
    page_w = A4[0] - 32 * mm

    if layout in ("single", "timeline"):
        head = [P(d.get("name", ""), "name")] + ([P(d["headline"], "head")] if d.get("headline") else []) + [P(contact, "muted")] + ([P(links, "muted")] if links else [])
        if pic:
            t = Table([[head, Image(io.BytesIO(pic), 22 * mm, 22 * mm)]], colWidths=[page_w - 26 * mm, 26 * mm]); t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)])); story.append(t)
        else:
            story += head
        story += [Spacer(1, 3), HRFlowable(width="100%", thickness=1.2, color=ac)] + main_blocks(layout == "timeline") + tail_blocks()
    elif layout == "centered":
        story += [P(d.get("name", ""), "cname")]
        if d.get("headline"):
            story.append(P(d["headline"], "chead"))
        story += [P(contact, "cmuted")] + ([P(links, "cmuted")] if links else [])
        story += [Spacer(1, 4), HRFlowable(width="40%", thickness=1.4, color=ac, hAlign="CENTER")] + main_blocks() + tail_blocks()
    elif layout == "banner":
        left = [Paragraph(esc(d.get("name", "")), st["bname"])] + ([Paragraph(esc(d["headline"]), st["bhead"])] if d.get("headline") else []) + [Spacer(1, 3), Paragraph(esc(contact), st["bmuted"])] + ([Paragraph(esc(links), st["bmuted"])] if links else [])
        cells = [[left, Image(io.BytesIO(pic), 24 * mm, 24 * mm) if pic else ""]]
        band = Table(cells, colWidths=[page_w - 30 * mm if pic else page_w, 30 * mm if pic else 0.1], hAlign="LEFT")
        band.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), ac), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 12), ("RIGHTPADDING", (0, 0), (-1, -1), 12), ("TOPPADDING", (0, 0), (-1, -1), 14), ("BOTTOMPADDING", (0, 0), (-1, -1), 14)]))
        story += [band, Spacer(1, 4)] + main_blocks() + tail_blocks()
    else:  # sidebar (dark) or sidebar-light
        dark = layout == "sidebar"
        sd, sh = ("side", "sidehead") if dark else ("lside", "lsidehead")
        side: list = []
        if pic:
            side += [Image(io.BytesIO(pic), 28 * mm, 28 * mm, hAlign="LEFT"), Spacer(1, 6)]
        if dark:
            side += [Paragraph(esc(d.get("name", "")), S("sn", fontName=FB, fontSize=17, leading=20, textColor=colors.white)), Spacer(1, 3)]
            if d.get("headline"):
                side.append(Paragraph(esc(d["headline"]), st["side"]))
        side.append(Paragraph("CONTACT", st[sh]))
        for x in (d.get("email"), d.get("phone"), d.get("location"), *(d.get("links") or {}).values()):
            if x:
                side.append(Paragraph(esc(x), st[sd]))
        if d.get("skills"):
            side.append(Paragraph("SKILLS", st[sh])); side += [Paragraph("• " + esc(s), st[sd]) for s in d["skills"]]
        if d.get("languages"):
            side.append(Paragraph("LANGUAGES", st[sh])); side += [Paragraph(esc(f"{l.get('name')} — {l.get('level')}"), st[sd]) for l in d["languages"]]
        if d.get("certifications"):
            side.append(Paragraph("CERTIFICATIONS", st[sh])); side += [Paragraph("• " + esc(c), st[sd]) for c in d["certifications"]]
        main: list = []
        if not dark:
            main += [P(d.get("name", ""), "name")] + ([P(d["headline"], "head")] if d.get("headline") else []) + [Spacer(1, 2), HRFlowable(width="100%", thickness=1.2, color=ac)]
        main += main_blocks() or [P("")]
        t = Table([[side, main]], colWidths=[58 * mm, 110 * mm])
        style = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (0, 0), 9), ("RIGHTPADDING", (0, 0), (0, 0), 9), ("TOPPADDING", (0, 0), (-1, -1), 10), ("LEFTPADDING", (1, 0), (1, 0), 12), ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]
        style.append(("BACKGROUND", (0, 0), (0, 0), ac if dark else colors.HexColor("#eef2f7")))
        t.setStyle(TableStyle(style)); story.append(t)
    doc.build(story)
    return buf.getvalue()
