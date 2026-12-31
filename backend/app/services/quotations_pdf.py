"""English PDF exporter for Quotation Revisions using ReportLab."""

from __future__ import annotations

import io
from decimal import Decimal

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.quotations import QuotationDetailResponse
from app.services.pdf_arabic import ensure_arabic_font, shape_ar, shape_ar_xml


def _fmt(val: Decimal | None, currency: str = "") -> str:
    if val is None:
        return "0.00"
    s = f"{val:,.2f}"
    return f"{currency} {s}".strip() if currency else s


def render_quotation_pdf_en(
    *,
    company_name: str,
    quotation: QuotationDetailResponse,
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"{quotation.quotation_number} - Rev {quotation.current_revision_number}",
    )

    navy = colors.HexColor("#0B172A")
    teal = colors.HexColor("#19B5A5")
    slate = colors.HexColor("#334155")
    light_bg = colors.HexColor("#F1F5F9")
    border = colors.HexColor("#CBD5E1")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("QTitle", parent=styles["Heading1"], fontSize=16, textColor=navy, spaceAfter=2)
    sub_style = ParagraphStyle("QSub", parent=styles["Normal"], fontSize=9, textColor=teal, spaceAfter=10)
    sec_style = ParagraphStyle("QSec", parent=styles["Heading3"], fontSize=11, textColor=navy, spaceBefore=10, spaceAfter=4)
    normal_sm = ParagraphStyle("QNorm", parent=styles["Normal"], fontSize=8.5, textColor=slate)

    rev = quotation.current_revision
    story: list = [
        Paragraph(company_name, title_style),
        Paragraph(
            f"COMMERCIAL QUOTATION  |  {quotation.quotation_number} (Rev {rev.revision_number})",
            sub_style,
        ),
    ]

    meta = [
        ["Title", quotation.title or "-", "Status", quotation.status.replace("_", " ").upper()],
        ["Customer", quotation.customer_name or "-", "Currency", rev.currency_code],
        ["Project", f"{quotation.project_code or ''} {quotation.project_name or ''}".strip() or "-", "Valid Until", str(quotation.valid_until or "-")],
    ]
    mt = Table(meta, colWidths=[26 * mm, 70 * mm, 28 * mm, 58 * mm])
    mt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), light_bg),
                ("BACKGROUND", (2, 0), (2, -1), light_bg),
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(mt)
    story.append(Spacer(1, 8))

    rows = [["Code", "Description", "Unit", "Qty", "Unit Price", "Total"]]
    for item in quotation.items:
        desc = item.description + (" (Optional)" if item.is_optional else "")
        rows.append(
            [
                item.item_code or "-",
                Paragraph(desc, normal_sm),
                item.unit_label or "-",
                f"{item.quantity:,.2f}",
                _fmt(item.unit_price),
                _fmt(item.line_total),
            ]
        )
    it = Table(rows, colWidths=[22 * mm, 68 * mm, 16 * mm, 20 * mm, 26 * mm, 30 * mm], repeatRows=1)
    it.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, border),
                ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(it)

    story.append(Paragraph("Financial Summary", sec_style))
    sum_rows = [
        ["Subtotal", _fmt(rev.subtotal, rev.currency_code)],
        [f"Discount ({rev.discount_type})", f"-{_fmt(rev.discount_amount, rev.currency_code)}"],
        ["Additional Costs", _fmt(rev.additional_costs, rev.currency_code)],
        [f"Tax ({rev.tax_percent:.2f}%)" if rev.tax_applicable else "Tax (Excluded)", _fmt(rev.tax_amount, rev.currency_code)],
        ["GRAND TOTAL", _fmt(rev.total_amount, rev.currency_code)],
    ]
    st = Table(sum_rows, colWidths=[112 * mm, 70 * mm])
    st.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BACKGROUND", (0, -1), (-1, -1), navy),
                ("TEXTCOLOR", (0, -1), (-1, -1), colors.white),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(st)

    if quotation.terms_and_conditions:
        story.append(Paragraph("Terms &amp; Conditions", sec_style))
        story.append(Paragraph(quotation.terms_and_conditions, normal_sm))

    story.append(Spacer(1, 18))
    sig = Table(
        [["Authorized Company Signature", "Client Acceptance Signature"], ["___________________________", "___________________________"]],
        colWidths=[91 * mm, 91 * mm],
    )
    sig.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("FONTSIZE", (0, 0), (-1, -1), 8.5), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("TOPPADDING", (0, 1), (-1, 1), 16)]))
    story.append(sig)

    doc.build(story)
    return buf.getvalue()


def render_quotation_pdf_ar(
    *,
    company_name: str,
    quotation: QuotationDetailResponse,
) -> bytes:
    """Arabic RTL PDF exporter for Quotation Revisions using bundled Noto Sans Arabic."""
    font_name = ensure_arabic_font()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"{quotation.quotation_number} - Rev {quotation.current_revision_number}",
    )

    navy = colors.HexColor("#0B172A")
    teal = colors.HexColor("#19B5A5")
    slate = colors.HexColor("#334155")
    light_bg = colors.HexColor("#F1F5F9")
    border = colors.HexColor("#CBD5E1")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "QArTitle",
        parent=styles["Heading1"],
        fontName=font_name,
        fontSize=15,
        textColor=navy,
        alignment=2,  # RIGHT
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "QArSub",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=9,
        textColor=teal,
        alignment=2,
        spaceAfter=10,
    )
    sec_style = ParagraphStyle(
        "QArSec",
        parent=styles["Heading3"],
        fontName=font_name,
        fontSize=11,
        textColor=navy,
        alignment=2,
        spaceBefore=10,
        spaceAfter=4,
    )
    normal_rtl = ParagraphStyle(
        "QArNorm",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=8.5,
        textColor=slate,
        alignment=2,
    )

    rev = quotation.current_revision
    story: list = [
        Paragraph(shape_ar_xml(company_name), title_style),
        Paragraph(
            shape_ar_xml(f"عرض سعر تجاري | {quotation.quotation_number} (مراجعة {rev.revision_number})"),
            sub_style,
        ),
    ]

    meta = [
        [shape_ar(quotation.status.replace("_", " ").upper()), shape_ar("الحالة"), shape_ar(quotation.title or "-"), shape_ar("العنوان")],
        [shape_ar(rev.currency_code), shape_ar("العملة"), shape_ar(quotation.customer_name or "-"), shape_ar("العميل")],
        [
            shape_ar(str(quotation.valid_until or "-")),
            shape_ar("ساري حتى"),
            shape_ar(f"{quotation.project_code or ''} {quotation.project_name or ''}".strip() or "-"),
            shape_ar("المشروع"),
        ],
    ]
    mt = Table(meta, colWidths=[58 * mm, 28 * mm, 70 * mm, 26 * mm])
    mt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (1, 0), (1, -1), light_bg),
                ("BACKGROUND", (3, 0), (3, -1), light_bg),
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(mt)
    story.append(Spacer(1, 8))

    rows: list = [[
        shape_ar("الإجمالي"),
        shape_ar("سعر الوحدة"),
        shape_ar("الكمية"),
        shape_ar("الوحدة"),
        shape_ar("الوصف"),
        shape_ar("الكود"),
    ]]
    for item in quotation.items:
        desc = item.description + (" (اختياري)" if item.is_optional else "")
        rows.append(
            [
                _fmt(item.line_total),
                _fmt(item.unit_price),
                f"{item.quantity:,.2f}",
                shape_ar(item.unit_label or "-"),
                Paragraph(shape_ar_xml(desc), normal_rtl),
                shape_ar(item.item_code or "-"),
            ]
        )
    it = Table(rows, colWidths=[30 * mm, 26 * mm, 20 * mm, 16 * mm, 68 * mm, 22 * mm], repeatRows=1)
    it.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), navy),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, border),
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(it)

    story.append(Paragraph(shape_ar_xml("الملخص المالي"), sec_style))
    sum_rows = [
        [_fmt(rev.subtotal, rev.currency_code), shape_ar("الإجمالي الفرعي")],
        [f"-{_fmt(rev.discount_amount, rev.currency_code)}", shape_ar(f"الخصم ({rev.discount_type})")],
        [_fmt(rev.additional_costs, rev.currency_code), shape_ar("تكاليف إضافية")],
        [
            _fmt(rev.tax_amount, rev.currency_code),
            shape_ar(f"الضريبة ({rev.tax_percent:.2f}%)" if rev.tax_applicable else "الضريبة (غير شاملة)"),
        ],
        [_fmt(rev.total_amount, rev.currency_code), shape_ar("الإجمالي النهائي")],
    ]
    st = Table(sum_rows, colWidths=[70 * mm, 112 * mm])
    st.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("ALIGN", (0, 0), (-1, -1), "RIGHT"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("BACKGROUND", (0, -1), (-1, -1), navy),
                ("TEXTCOLOR", (0, -1), (-1, -1), colors.white),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(st)

    if quotation.terms_and_conditions:
        story.append(Paragraph(shape_ar_xml("الشروط والأحكام"), sec_style))
        story.append(Paragraph(shape_ar_xml(quotation.terms_and_conditions), normal_rtl))

    story.append(Spacer(1, 18))
    sig = Table(
        [
            [shape_ar("توقيع العميل"), shape_ar("توقيع الشركة المعتمد")],
            ["___________________________", "___________________________"],
        ],
        colWidths=[91 * mm, 91 * mm],
    )
    sig.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TOPPADDING", (0, 1), (-1, 1), 16),
            ]
        )
    )
    story.append(sig)

    doc.build(story)
    return buf.getvalue()
