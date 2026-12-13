"""Renders a stored report as a PDF."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Flowable, Paragraph, SimpleDocTemplate, Spacer

from app.domain.models import ResultView

MARGIN = 0.75 * inch


def render_pdf(result: ResultView) -> bytes:
    styles = getSampleStyleSheet()
    story: list[Flowable] = [
        Paragraph("Miraat screening report", styles["Title"]),
        Paragraph(f"Report {str(result.id)[:8]}, {result.created_at:%d %B %Y}", styles["Normal"]),
        Spacer(1, 0.2 * inch),
    ]
    for section in result.sections:
        story.append(Paragraph(escape(section.heading), styles["Heading2"]))
        story.extend(
            Paragraph(escape(line), styles["BodyText"])
            for line in section.body.splitlines()
            if line.strip()
        )
    buffer = BytesIO()
    SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
    ).build(story)
    return buffer.getvalue()
