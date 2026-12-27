"""Markdown and PDF report export service with English and Hindi (Devanagari) font support."""

from io import BytesIO
from pathlib import Path
from typing import Any

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from app.models.report import ResearchReport
from app.services.translation_service import get_localized_report_view

_UNICODE_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\Nirmala.ttf",
    r"C:\Windows\Fonts\NirmalaUI.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
]


def _ensure_unicode_font() -> str:
    """Register a Devanagari-capable Unicode TTF font if present, else fall back to Helvetica."""
    font_name = "NyxUnicode"
    if font_name in pdfmetrics.getRegisteredFontNames():
        return font_name
    for path in _UNICODE_FONT_CANDIDATES:
        if Path(path).exists():
            try:
                pdfmetrics.registerFont(TTFont(font_name, path))
                return font_name
            except Exception:
                pass
    return "Helvetica"


def render_report_markdown(report: ResearchReport, lang: str | None = None) -> str:
    """Build complete structured Markdown document for export in the requested language."""
    view: dict[str, Any] = get_localized_report_view(report, lang)
    if str(view.get("markdown_content", "")).strip():
        return str(view["markdown_content"])

    active_lang = view["active_language"]
    headings = (
        {
            "exec": "कार्यकारी सारांश",
            "method": "शोध पद्धति",
            "limits": "सीमाएँ",
            "concl": "निष्कर्ष",
        }
        if active_lang == "hi"
        else {
            "exec": "Executive Summary",
            "method": "Research Methodology",
            "limits": "Limitations",
            "concl": "Conclusions",
        }
    )

    parts = [
        f"# {view['title']}",
        "",
        f"*Generated: {report.created_at.strftime('%Y-%m-%d %H:%M UTC')}*",
        "",
        f"## {headings['exec']}",
        view["executive_summary"],
        "",
        f"## {headings['method']}",
        view["methodology"],
        "",
    ]
    for section in sorted(view["sections"], key=lambda s: s["order_index"]):
        parts.extend([f"## {section['title']}", section["content_markdown"], ""])
    parts.extend(
        [
            f"## {headings['limits']}",
            view["limitations"],
            "",
            f"## {headings['concl']}",
            view["conclusions"],
            "",
        ]
    )
    return "\n".join(parts)


def render_report_pdf(report: ResearchReport, lang: str | None = None) -> bytes:
    """Render a clean editorial PDF from a ResearchReport using ReportLab."""
    view: dict[str, Any] = get_localized_report_view(report, lang)
    active_lang = view["active_language"]
    font_name = _ensure_unicode_font() if active_lang == "hi" else "Helvetica"

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.85 * inch,
        rightMargin=0.85 * inch,
        topMargin=0.85 * inch,
        bottomMargin=0.85 * inch,
        title=view["title"],
        author="Nyx Research Platform",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "NyxTitle",
        parent=styles["Heading1"],
        fontName=font_name,
        fontSize=18,
        leading=24,
        spaceAfter=10,
    )
    heading_style = ParagraphStyle(
        "NyxHeading",
        parent=styles["Heading2"],
        fontName=font_name,
        fontSize=13,
        leading=18,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "NyxBody",
        parent=styles["BodyText"],
        fontName=font_name,
        fontSize=10,
        leading=15,
        spaceAfter=6,
    )
    meta_style = ParagraphStyle(
        "NyxMeta",
        parent=styles["Italic"],
        fontName=font_name,
        fontSize=9,
        leading=13,
    )

    def _safe_html(text: str) -> str:
        return (
            text.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\n\n", "<br/><br/>")
            .replace("\n", "<br/>")
        )

    headings = (
        {
            "exec": "कार्यकारी सारांश",
            "method": "शोध पद्धति",
            "limits": "सीमाएँ",
            "concl": "निष्कर्ष",
        }
        if active_lang == "hi"
        else {
            "exec": "Executive Summary",
            "method": "Methodology",
            "limits": "Limitations",
            "concl": "Conclusions",
        }
    )

    story = [
        Paragraph(_safe_html(view["title"]), title_style),
        Paragraph(
            f"Generated {report.created_at.strftime('%Y-%m-%d %H:%M UTC')} · Nyx Intelligence Report ({active_lang.upper()})",
            meta_style,
        ),
        Spacer(1, 12),
        Paragraph(headings["exec"], heading_style),
        Paragraph(_safe_html(view["executive_summary"]), body_style),
        Paragraph(headings["method"], heading_style),
        Paragraph(_safe_html(view["methodology"]), body_style),
    ]

    for section in sorted(view["sections"], key=lambda s: s["order_index"]):
        story.append(Paragraph(_safe_html(section["title"]), heading_style))
        story.append(Paragraph(_safe_html(section["content_markdown"]), body_style))

    story.extend(
        [
            Paragraph(headings["limits"], heading_style),
            Paragraph(_safe_html(view["limitations"]), body_style),
            Paragraph(headings["concl"], heading_style),
            Paragraph(_safe_html(view["conclusions"]), body_style),
        ]
    )
    doc.build(story)
    return buffer.getvalue()
