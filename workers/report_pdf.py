"""
Pravljenje PDF fajla izveštaja (reportlab). Ne zna ništa o Flask-u ni Redis-u,
pa može da se testira samo sa rečnikom podataka:

    from workers.report_pdf import build_pdf
    build_pdf(data, "probni.pdf")

Koristi DejaVu Sans iz foldera fonts/, jer ugrađeni reportlab fontovi nemaju
slova č, ć i đ.
"""
import os
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fonts")
FONT = "DejaVuSans"
FONT_BOLD = "DejaVuSans-Bold"

_fonts_registered = False


def _register_fonts():
    global _fonts_registered
    if _fonts_registered:
        return
    pdfmetrics.registerFont(TTFont(FONT, os.path.join(FONTS_DIR, "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, os.path.join(FONTS_DIR, "DejaVuSans-Bold.ttf")))
    _fonts_registered = True


def build_pdf(data, output_path):
    _register_fonts()

    title = ParagraphStyle("title", fontName=FONT_BOLD, fontSize=20, leading=26, spaceAfter=4)
    subtitle = ParagraphStyle("subtitle", fontName=FONT, fontSize=10, leading=14, textColor=colors.grey)
    heading = ParagraphStyle("heading", fontName=FONT_BOLD, fontSize=13, leading=18, spaceBefore=16, spaceAfter=6)
    body = ParagraphStyle("body", fontName=FONT, fontSize=11, leading=16)
    note = ParagraphStyle(
        "note", fontName=FONT, fontSize=9, leading=13,
        textColor=colors.HexColor("#8a5a00"), backColor=colors.HexColor("#fff4d6"),
        borderPadding=6, spaceBefore=10,
    )

    doc = SimpleDocTemplate(
        output_path, pagesize=A4,
        leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
        title="Izveštaj platforme", author="Ribolov",
    )

    story = [
        Paragraph("Izveštaj platforme", title),
        Paragraph(f"Generisano: {datetime.now().strftime('%d.%m.%Y. %H:%M')}", subtitle),
    ]

    if data.get("is_demo"):
        story.append(Paragraph(
            "Napomena: izveštaj sadrži probne (demo) podatke, a ne stvarne podatke iz baze.", note
        ))

    # --- Ukupan broj ulova i najčešća riba ---
    fish = data["most_caught_fish"]
    story.append(Paragraph("Opšta statistika", heading))
    summary = Table(
        [
            ["Ukupan broj zabeleženih ulova", str(data["total_catches"])],
            ["Najčešće ulovljena vrsta ribe", f"{fish['species']} ({fish['count']} {'ulov' if fish['count'] == 1 else 'ulova'})"],
        ],
        colWidths=[8.5 * cm, 8.5 * cm],
    )
    summary.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), FONT),
        ("FONTNAME", (1, 0), (1, -1), FONT_BOLD),
        ("FONTSIZE", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.lightgrey),
    ]))
    story.append(summary)

    # --- Top 5 autora ---
    story.append(Paragraph("Top 5 autora po prosečnoj oceni lokacija", heading))
    authors = data["top_authors"][:5]
    if authors:
        rows = [["#", "Autor", "Prosečna ocena", "Broj lokacija"]]
        for i, a in enumerate(authors, start=1):
            rows.append([str(i), Paragraph(escape(a["name"]), body), f"{a['avg_rating']:.2f}", str(a["locations"])])
        table = Table(rows, colWidths=[1.2 * cm, 8 * cm, 4 * cm, 3.8 * cm], repeatRows=1)
        table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, 0), FONT_BOLD),
            ("FONTNAME", (0, 1), (-1, -1), FONT),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f4e79")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ALIGN", (2, 0), (3, -1), "CENTER"),
            ("ALIGN", (0, 0), (0, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f6fa")]),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
        ]))
        story.append(table)
    else:
        story.append(Paragraph("Još nema autora sa ocenjenim lokacijama.", body))

    story.append(Spacer(1, 12))
    doc.build(story)
