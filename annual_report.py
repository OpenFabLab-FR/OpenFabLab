"""Génération du rapport annuel d'activité de la structure utilisatrice."""

from __future__ import annotations

import io
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.shared import Cm, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Table, TableStyle
from annual_sections import LABELS
from i18n import report_number, t
from report_territory import DIFFUSION_LABELS, EXPLANATION, docx_map, pdf_legend, vector_map


BLUE = "#2e718f"
BLUE_DARK = "#1f5065"
RED = "#e30613"
LIGHT = "#eef3f4"
TEXT = "#20282b"


def _paragraphs(value):
    return [line.strip() for line in (value or "").splitlines() if line.strip()]


def _metric_rows(statistics):
    summary = statistics["selected_summary"]
    services = statistics["service_statistics"]
    return [
        ("Passages usagers", summary["sessions"]),
        ("Visiteurs", summary["visitors"]),
        ("Usagers distincts", summary["unique_users"]),
        ("Temps de présence", f"{str(summary['hours']).replace('.', ',')} h"),
        ("Animations passées", services["animations"]),
        ("Réalisée", services["animations_held"]),
        ("Annulée", services["animations_cancelled"]),
        ("Non proposée", services["animations_not_offered"]),
        ("Participations renseignées", services["animation_participants"]),
        ("Présents sur inscription", services["animation_registered_present"]),
        ("Présents non inscrits", services["animation_anonymous"]),
        ("Durée des animations", _minutes_label(services["animation_duration_minutes"])),
        ("Créneaux réservables", services["reservations"]),
        ("Participants aux réservations", services["reservation_participants"]),
        ("Durée des réservations", _minutes_label(services["reservation_duration_minutes"])),
        ("Locations de machines", services["rentals"]),
        ("Recettes réservations et locations", f"{services['revenue']} €"),
    ]


def _minutes_label(value):
    hours, minutes = divmod(max(0, int(value or 0)), 60)
    if hours:
        return f"{hours} h {minutes:02d} min"
    return f"{minutes} min"


def _statistics_note(statistics):
    coverage=statistics.get('coverage',{})
    text=' '.join(filter(None,(coverage.get('message'),coverage.get('period'))))
    missing=statistics['service_statistics'].get('animation_presence_incomplete',0)
    if missing:text+=f' {missing} animation(s) passée(s) : présences incomplètes ou non renseignées. Les participations indiquées ne sont pas un total exhaustif.'
    return text


def _distribution_rows(rows):
    return [(row['label'],report_number(row['count']),report_number(row['percentage'],1)+' %')
            for row in rows if row.get('count')]


def _metric_value(value):
    return report_number(value) if isinstance(value,int) else str(value)


def _structure_identity(structure):
    structure = structure or {"name": "Mon FabLab", "description": "Espace de fabrication numérique", "address": ""}
    name = structure.get("name") or "FabLab"
    description = structure.get("description") or ""
    address = structure.get("address") or ""
    subtitle = " · ".join(part for part in (name, description) if part)
    footer = " - ".join(part for part in (name, description) if part)
    if address:
        footer += " · " + address
    return name, subtitle, footer


def generate_activity_report_docx(report, statistics, logo_path: Path | None = None,
                                  structure=None, *, automatic=None) -> bytes:
    name, subtitle_text, footer_text = _structure_identity(structure)
    document = Document()
    section = document.sections[0]
    section.top_margin = Cm(1.1)
    section.bottom_margin = Cm(1.2)
    section.left_margin = Cm(1.3)
    section.right_margin = Cm(1.3)
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    normal = document.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(8.5)
    normal.font.color.rgb = RGBColor.from_string(TEXT.lstrip("#"))
    normal.paragraph_format.space_after = Pt(2)
    for style_name, size, color in (
        ("Title", 21, BLUE_DARK), ("Heading 1", 12.5, BLUE_DARK), ("Heading 2", 9, RED)
    ):
        style = document.styles[style_name]
        style.font.name = "Arial"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color.lstrip("#"))

    title = document.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.paragraph_format.space_after = Pt(1)
    title.add_run(f"Rapport d’activité {report['year']}")
    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run(subtitle_text)
    run.bold = True
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor.from_string(RED.lstrip("#"))

    if report.get("introduction"):
        document.add_heading("Présentation de l’année", level=1)
        for text in _paragraphs(report["introduction"]):
            document.add_paragraph(text)

    if automatic is None or automatic['active'].get('frequency'):
        document.add_heading("Chiffres clés", level=1)
        if _statistics_note(statistics):document.add_paragraph(_statistics_note(statistics))
    metrics = (_metric_rows(statistics) if automatic is None else automatic['sections'].get('frequency',[]))
    table = document.add_table(rows=0, cols=3) if metrics else None
    if table is not None:
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        table.style = "Light Shading Accent 1"
    for index in range(0, len(metrics), 3):
        row = table.add_row()
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        cells = row.cells
        for cell in cells:
            cell.width = Cm(6.1)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        for cell, metric in zip(cells, metrics[index:index + 3]):
            paragraph = cell.paragraphs[0]
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.keep_with_next = index+3<len(metrics)
            run = paragraph.add_run(_metric_value(metric[1]))
            run.bold = True
            run.font.size = Pt(13)
            run.font.color.rgb = RGBColor.from_string(BLUE.lstrip("#"))
            label = paragraph.add_run(f"\n{t(metric[0])}")
            label.font.size = Pt(7.5)

    for field, heading in (
        ("highlights", "Temps forts et animations"),
        ("new_equipment", "Nouveaux équipements"),
        ("changes", "Fonctionnement, changements et nouveautés"),
        ("partnerships", "Partenariats et projets"),
    ):
        if report.get(field):
            document.add_heading(heading, level=1)
            for text in _paragraphs(report[field]):
                document.add_paragraph(text)

    if (automatic is None or automatic['active'].get('frequency')) and statistics["selected_summary"]["unique_users"]:
        document.add_heading("Profil des publics", level=1)
        for heading,key in (("Genres","gender_rows"),("Tranches d’âge","age_rows"),("Pays de nationalité","nationality_rows")):
            rows=_distribution_rows(statistics[key])
            if not rows:continue
            p=document.add_paragraph()
            p.paragraph_format.keep_with_next=True
            p.add_run(t(heading)).bold=True
            group=document.add_table(rows=0,cols=3)
            group.autofit=False
            for column,width in zip(group.columns,(12.6,2.4,3.2)):column.width=Cm(width)
            for values in rows:
                row=group.add_row()
                row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
                for index,(cell,text) in enumerate(zip(row.cells,values)):
                    p=cell.paragraphs[0]
                    p.paragraph_format.space_after=Pt(0)
                    if index:p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
                    p.add_run(text)

    if automatic:
        for key,rows in automatic['sections'].items():
            if key=='frequency' or not rows:continue
            document.add_heading(LABELS[key],level=1)
            for label,value in rows:
                p=document.add_paragraph()
                if value is None:p.add_run(t(label))
                else:p.add_run(t(label)+' : ').bold=True;p.add_run(_metric_value(value))
        area=automatic.get('territory')
        if area and area.get('shapes'):
            document.add_heading('Rayonnement territorial',level=1)
            p=document.add_paragraph('Usagers uniques, par commune. '+area['period'])
            p.paragraph_format.keep_with_next=True
            picture=document.add_picture(docx_map(area),width=Cm(15.8))
            picture._inline.docPr.set('descr',t('Usagers uniques, par commune'))
            document.paragraphs[-1].alignment=WD_ALIGN_PARAGRAPH.CENTER
            document.paragraphs[-1].paragraph_format.keep_with_next=True
            legend=document.add_paragraph()
            from report_territory import PALETTE
            for index,(label,color) in enumerate(zip(DIFFUSION_LABELS,PALETTE)):
                if index:legend.add_run('   ')
                legend.add_run('■ ').font.color.rgb=RGBColor.from_string(color[1:])
                legend.add_run(label)
            document.add_paragraph(EXPLANATION)
            document.add_paragraph(area['attribution'])
            if area['note']:document.add_paragraph(area['note'])
        elif area and area.get('note'):
            document.add_heading('Rayonnement territorial',level=1)
            document.add_paragraph(t(area['note']))

    if report.get("additional_notes"):
        document.add_heading("Compléments", level=1)
        for text in _paragraphs(report["additional_notes"]):
            document.add_paragraph(text)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer_run = footer.add_run(footer_text)
    footer_run.font.size = Pt(7)
    stream = io.BytesIO()
    document.save(stream)
    return stream.getvalue()


def generate_activity_report_pdf(report, statistics, logo_path: Path | None = None,
                                 structure=None, *, automatic=None) -> bytes:
    name, subtitle_text, footer_text = _structure_identity(structure)
    stream = io.BytesIO()
    document = SimpleDocTemplate(
        stream, pagesize=A4, leftMargin=12 * mm, rightMargin=12 * mm,
        topMargin=10 * mm, bottomMargin=12 * mm,
        title=f"Rapport d'activité {report['year']} {name}",
        author=name,
    )
    sample = getSampleStyleSheet()
    title = ParagraphStyle(
        "ReportTitle", parent=sample["Title"], fontName="Helvetica-Bold",
        fontSize=20, leading=23, textColor=colors.HexColor(BLUE_DARK), alignment=TA_CENTER,
    )
    h1 = ParagraphStyle(
        "ReportH1", parent=sample["Heading1"], fontName="Helvetica-Bold",
        fontSize=12, leading=14, spaceBefore=3.5 * mm, spaceAfter=1.5 * mm,
        textColor=colors.HexColor(BLUE_DARK),
    )
    h2 = ParagraphStyle(
        "ReportH2", parent=sample["Heading2"], fontName="Helvetica-Bold",
        fontSize=8.5, leading=10, textColor=colors.HexColor(RED), spaceBefore=1.5 * mm,
    )
    body = ParagraphStyle(
        "ReportBody", parent=sample["BodyText"], fontName="Helvetica",
        fontSize=8.2, leading=10.5, textColor=colors.HexColor(TEXT), spaceAfter=1.5 * mm,
    )
    h1.keepWithNext=True
    keep_body=ParagraphStyle('KeepBody',parent=body,keepWithNext=True)
    story = []
    story.extend([
        Paragraph(f"Rapport d’activité {report['year']}", title),
        Paragraph(escape(subtitle_text), ParagraphStyle("Sub", parent=h2, alignment=TA_CENTER, fontSize=10)),
    ])
    if report.get("introduction"):
        story.append(Paragraph("Présentation de l’année", h1))
        story.extend(Paragraph(escape(text), body) for text in _paragraphs(report["introduction"]))

    if automatic is None or automatic['active'].get('frequency'):
        story.append(Paragraph("Chiffres clés", h1))
        if _statistics_note(statistics):story.append(Paragraph(escape(_statistics_note(statistics)), keep_body))
    metrics = (_metric_rows(statistics) if automatic is None else automatic['sections'].get('frequency',[]))
    metric_cells = []
    for label, value in metrics:
        metric_cells.append(Paragraph(f"<font size='12.5' color='{BLUE}'><b>{escape(_metric_value(value))}</b></font><br/><font size='8'>{escape(t(label))}</font>", ParagraphStyle("Metric", parent=body, alignment=TA_CENTER, leading=13)))
    metric_data = [metric_cells[index:index + 3] for index in range(0, len(metric_cells), 3)]
    if metric_data:
        metric_table = Table(metric_data, colWidths=[61 * mm] * 3)
        metric_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(LIGHT)),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#d9e2e4")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d9e2e4")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ]))
        story.append(KeepTogether([metric_table]))

    for field, heading in (
        ("highlights", "Temps forts et animations"),
        ("new_equipment", "Nouveaux équipements"),
        ("changes", "Fonctionnement, changements et nouveautés"),
        ("partnerships", "Partenariats et projets"),
    ):
        if report.get(field):
            story.append(Paragraph(heading, h1))
            story.extend(Paragraph(escape(text), body) for text in _paragraphs(report[field]))

    if (automatic is None or automatic['active'].get('frequency')) and statistics["selected_summary"]["unique_users"]:
        story.append(Paragraph("Profil des publics", h1))
        for heading,key in (("Genres","gender_rows"),("Tranches d’âge","age_rows"),("Pays de nationalité","nationality_rows")):
            rows=_distribution_rows(statistics[key])
            if not rows:continue
            cells=[[Paragraph('<b>'+escape(t(heading))+'</b>',body),'','']]
            cells.extend([[Paragraph(escape(label),body),count,part] for label,count,part in rows])
            story.append(Table(cells,colWidths=[125*mm,24*mm,29*mm],repeatRows=1,style=TableStyle([
                ('SPAN',(0,0),(-1,0)),('BACKGROUND',(0,0),(-1,0),colors.HexColor(LIGHT)),
                ('ALIGN',(1,1),(-1,-1),'RIGHT'),('FONTSIZE',(1,1),(-1,-1),8.2),
                ('TOPPADDING',(0,0),(-1,-1),1),('BOTTOMPADDING',(0,0),(-1,-1),1)])))
    if automatic:
        for key,rows in automatic['sections'].items():
            if key=='frequency' or not rows:continue
            story.append(Paragraph(LABELS[key],h1))
            for label,value in rows:
                story.append(Paragraph(escape(t(label)) if value is None else '<b>'+escape(t(label))+'</b> : '+escape(_metric_value(value)),body))
        area=automatic.get('territory')
        if area and area.get('shapes'):
            width=166*mm
            story.append(KeepTogether([Paragraph('Rayonnement territorial',h1),
                Paragraph('Usagers uniques, par commune. '+escape(area['period']),body),vector_map(area,width),pdf_legend(width),
                Paragraph(EXPLANATION,body),Paragraph(escape(area['attribution']),body)]))
            if area['note']:story.append(Paragraph(escape(area['note']),body))
        elif area and area.get('note'):
            story.extend([Paragraph('Rayonnement territorial',h1),Paragraph(escape(t(area['note'])),body)])
    if report.get("additional_notes"):
        story.append(Paragraph("Compléments", h1))
        story.extend(Paragraph(escape(text), body) for text in _paragraphs(report["additional_notes"]))

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#69777c"))
        canvas.drawCentredString(A4[0] / 2, 8 * mm, f"{footer_text} · page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    return stream.getvalue()
