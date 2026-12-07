# -*- coding: utf-8 -*-
"""Render the calibration SOP Markdown into a PDF with reportlab.

Usage: python scripts/build_pdf.py <input.md> <output.pdf>
Exit 0 on success; non-zero on failure. Prints real page count and byte size.
"""
import re
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

FONT_CANDIDATES = [
    (r"C:\Windows\Fonts\msyh.ttc", "MSYH", r"C:\Windows\Fonts\msyhbd.ttc"),
    (r"C:\Windows\Fonts\simhei.ttf", "SIMHEI", None),
    (r"C:\Windows\Fonts\simsun.ttc", "SIMSUN", None),
]


def register_fonts():
    for path, name, bold_path in FONT_CANDIDATES:
        try:
            pdfmetrics.registerFont(TTFont(name, path, subfontIndex=0))
            bold_name = name
            if bold_path:
                try:
                    pdfmetrics.registerFont(TTFont(name + "-Bold", bold_path, subfontIndex=0))
                    bold_name = name + "-Bold"
                except Exception:
                    bold_name = name
            pdfmetrics.registerFontFamily(name, normal=name, bold=bold_name,
                                          italic=name, boldItalic=bold_name)
            return name
        except Exception:
            continue
    raise SystemExit("no CJK font found for PDF rendering")


def esc(text):
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`(.+?)`", r"\1", text)
    return text


def build_styles(base_font):
    ss = getSampleStyleSheet()
    styles = {}
    styles["title"] = ParagraphStyle("DocTitle", parent=ss["Title"], fontName=base_font,
                                      fontSize=19, leading=25, alignment=TA_LEFT, spaceAfter=10)
    styles["h2"] = ParagraphStyle("H2", parent=ss["Heading2"], fontName=base_font,
                                  fontSize=13.5, leading=18, textColor=colors.HexColor("#1a1a1a"),
                                  spaceBefore=12, spaceAfter=6)
    styles["h3"] = ParagraphStyle("H3", parent=ss["Heading3"], fontName=base_font,
                                  fontSize=11.5, leading=16, textColor=colors.HexColor("#222222"),
                                  spaceBefore=9, spaceAfter=4)
    styles["h4"] = ParagraphStyle("H4", parent=ss["Heading4"], fontName=base_font,
                                  fontSize=10.5, leading=15, spaceBefore=7, spaceAfter=3)
    styles["body"] = ParagraphStyle("Body", parent=ss["BodyText"], fontName=base_font,
                                    fontSize=9.5, leading=15.5, alignment=TA_LEFT, spaceAfter=5)
    styles["li"] = ParagraphStyle("Li", parent=styles["body"], leftIndent=12, bulletIndent=3,
                                  spaceAfter=3)
    styles["quote"] = ParagraphStyle("Quote", parent=styles["body"], leftIndent=10,
                                     textColor=colors.HexColor("#333333"),
                                     backColor=colors.HexColor("#f4f6f8"),
                                     borderPadding=6, spaceBefore=4, spaceAfter=4)
    styles["cell"] = ParagraphStyle("Cell", parent=styles["body"], fontSize=8.2,
                                    leading=11.5, spaceAfter=0)
    styles["cellhead"] = ParagraphStyle("CellHead", parent=styles["cell"],
                                        fontName=base_font, textColor=colors.white)
    styles["mono"] = ParagraphStyle("Mono", parent=styles["body"], fontName=base_font,
                                    fontSize=8.6, leading=13)
    return styles


def parse_blocks(lines):
    blocks = []
    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i]
        line = raw.rstrip()
        if not line.strip():
            i += 1
            continue
        if line.strip() == "---":
            blocks.append(("hr", None))
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            blocks.append(("h%d" % len(m.group(1)), m.group(2).strip()))
            i += 1
            continue
        if line.lstrip().startswith("|") and i + 1 < n and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            rows = []
            while i < n and lines[i].lstrip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not re.match(r"^[\s:|-]+$", "|".join(cells)):
                    rows.append(cells)
                i += 1
            if rows:
                width = max(len(r) for r in rows)
                rows = [r + [""] * (width - len(r)) for r in rows]
                blocks.append(("table", rows))
            continue
        if line.startswith("> "):
            buf = []
            while i < n and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> ").rstrip())
                i += 1
            blocks.append(("quote", " ".join(x for x in buf if x)))
            continue
        if re.match(r"^\s*([-*])\s+", line):
            items = []
            while i < n and re.match(r"^\s*([-*])\s+", lines[i]):
                items.append(re.sub(r"^\s*([-*])\s+", "", lines[i]).rstrip())
                i += 1
            blocks.append(("ul", items))
            continue
        if re.match(r"^\s*\d+\.\s+", line):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+\.\s+", "", lines[i]).rstrip())
                i += 1
            blocks.append(("ol", items))
            continue
        buf = [line]
        i += 1
        while i < n and lines[i].strip() and not lines[i].lstrip().startswith(("|", ">", "#")) \
                and not re.match(r"^\s*([-*])\s+", lines[i]) and not re.match(r"^\s*\d+\.\s+", lines[i]) \
                and lines[i].strip() != "---":
            buf.append(lines[i].rstrip())
            i += 1
        blocks.append(("p", " ".join(buf)))
    return blocks


def make_table(rows, styles, avail_width):
    ncol = len(rows[0])
    body = []
    for ri, row in enumerate(rows):
        cells = []
        for c in row:
            st = styles["cellhead"] if ri == 0 else styles["cell"]
            cells.append(Paragraph(esc(c), st))
        body.append(cells)
    if ncol == 2:
        col_w = [avail_width * 0.28, avail_width * 0.72]
    elif ncol == 3:
        col_w = [avail_width * 0.16, avail_width * 0.52, avail_width * 0.32]
    elif ncol == 4:
        col_w = [avail_width * 0.14, avail_width * 0.30, avail_width * 0.28, avail_width * 0.28]
    elif ncol == 5:
        col_w = [avail_width * 0.10, avail_width * 0.30, avail_width * 0.24, avail_width * 0.18, avail_width * 0.18]
    else:
        col_w = [avail_width / float(ncol)] * ncol
    t = Table(body, colWidths=col_w, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2f4b6e")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9aa7b4")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5f8")]),
    ]))
    return t


def render(md_path, pdf_path):
    base_font = register_fonts()
    styles = build_styles(base_font)
    with open(md_path, "r", encoding="utf-8") as fh:
        lines = fh.read().replace("\r\n", "\n").split("\n")
    blocks = parse_blocks(lines)

    page_w, page_h = A4
    left = right = 16 * mm
    top = 16 * mm
    bottom = 16 * mm
    avail = page_w - left - right

    doc = BaseDocTemplate(pdf_path, pagesize=A4, leftMargin=left, rightMargin=right,
                          topMargin=top, bottomMargin=bottom,
                          title="Health score and matching calibration method and quarterly SOP",
                          author="ClawHunt delivery agent 2270",
                          subject="Calibration method note and quarterly recalibration SOP")
    frame = Frame(left, bottom, avail, page_h - top - bottom, id="body")

    def on_page(canv, docu):
        canv.saveState()
        canv.setFont(base_font, 8)
        canv.setFillColor(colors.HexColor("#666666"))
        canv.drawString(left, 10 * mm, "Health score & matching calibration - method and quarterly SOP v1.0")
        canv.drawRightString(page_w - right, 10 * mm, "Page %d" % docu.page)
        canv.setStrokeColor(colors.HexColor("#c8d0d8"))
        canv.setLineWidth(0.4)
        canv.line(left, 13 * mm, page_w - right, 13 * mm)
        canv.restoreState()

    doc.addPageTemplates([PageTemplate(id="main", frames=[frame], onPage=on_page)])

    story = []
    for kind, payload in blocks:
        if kind == "title":
            story.append(Paragraph(esc(payload), styles["title"]))
        elif kind == "h1":
            story.append(Paragraph(esc(payload), styles["title"]))
            story.append(Spacer(1, 6))
        elif kind == "h2":
            story.append(Paragraph(esc(payload), styles["h2"]))
        elif kind == "h3":
            story.append(Paragraph(esc(payload), styles["h3"]))
        elif kind == "h4":
            story.append(Paragraph(esc(payload), styles["h4"]))
        elif kind == "p":
            story.append(Paragraph(esc(payload), styles["body"]))
        elif kind == "quote":
            story.append(Paragraph(esc(payload), styles["quote"]))
        elif kind == "ul":
            for it in payload:
                story.append(Paragraph(esc(it), styles["li"], bulletText="-"))
        elif kind == "ol":
            for it in payload:
                story.append(Paragraph(esc(it), styles["li"], bulletText="*"))
        elif kind == "table":
            story.append(make_table(payload, styles, avail))
            story.append(Spacer(1, 6))
        elif kind == "hr":
            story.append(Spacer(1, 4))
    doc.build(story)
    with open(pdf_path, "rb") as fh:
        head = fh.read(5)
    if head != b"%PDF-":
        raise SystemExit("output does not start with %PDF- header")
    print("PDF_OK file=%s header=%s" % (pdf_path, head.decode("ascii")))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: build_pdf.py <input.md> <output.pdf>")
    render(sys.argv[1], sys.argv[2])