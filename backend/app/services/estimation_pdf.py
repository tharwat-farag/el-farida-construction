"""English PDF exporter for saved BOQ Cost Estimates using ReportLab.

Note on Arabic PDF support:
Right-to-left Arabic shaping and embedded Arabic TTF fonts are NOT bundled in this
slim container environment. English PDF export is fully supported; requesting
language='ar' returns an explicit notice rather than broken glyph output.
"""

from __future__ import annotations

import io
from decimal import Decimal

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas.estimation import EstimateDetailResponse
from app.services.pdf_arabic import ensure_arabic_font, shape_ar, shape_ar_xml


def _fmt(val: Decimal | None, currency: str = "") -> str:
    if val is None:
        return "0.00"
    formatted = f"{val:,.2f}"
    return f"{currency} {formatted}".strip() if currency else formatted


def render_estimate_pdf_en(
    *,
    company_name: str,
    estimate: EstimateDetailResponse,
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"{estimate.estimate_number or 'Estimate'} - {estimate.title}",
    )

    navy = colors.HexColor("#0B172A")
    teal = colors.HexColor("#19B5A5")
    slate = colors.HexColor("#334155")
    light_bg = colors.HexColor("#F1F5F9")
    border = colors.HexColor("#CBD5E1")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleNavy",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=navy,
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "SubTeal",
        parent=styles["Normal"],
        fontSize=9,
        textColor=teal,
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "SecHead",
        parent=styles["Heading3"],
        fontSize=11,
        textColor=navy,
        spaceBefore=10,
        spaceAfter=4,
    )
    normal_sm = ParagraphStyle(
        "NormSm",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=slate,
    )

    story: list = []
    story.append(Paragraph(company_name, title_style))
    story.append(
        Paragraph(
            f"BILL OF QUANTITIES &amp; COST ESTIMATE  |  "
            f"{estimate.estimate_number or 'DRAFT'} (Rev {estimate.revision_number})",
            subtitle_style,
        )
    )

    meta_data = [
        ["Estimate Title", estimate.title, "Status", estimate.status.upper()],
        ["Project", f"{estimate.project_code or ''} {estimate.project_name or ''}".strip() or "-", "Currency", estimate.currency_code],
        ["Customer", estimate.customer_name or "-", "Finish Level", estimate.finish_level.title()],
        ["Issue Date", str(estimate.issue_date or "-"), "Valid Until", str(estimate.valid_until or "-")],
    ]
    meta_table = Table(meta_data, colWidths=[30 * mm, 66 * mm, 28 * mm, 58 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), light_bg),
                ("BACKGROUND", (2, 0), (2, -1), light_bg),
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 6))

    for sec in estimate.sections:
        story.append(
            Paragraph(f"{sec.section_code} — {sec.section_name}", section_style)
        )
        rows = [["Code", "Description", "Unit", "Qty", "Unit Rate", "Total"]]
        for item in sec.items:
            rows.append(
                [
                    item.item_code,
                    Paragraph(item.description, normal_sm),
                    item.unit_code,
                    f"{item.quantity:,.2f}",
                    _fmt(item.unit_cost),
                    _fmt(item.total_cost),
                ]
            )
        rows.append(
            ["", "Section Subtotal", "", "", "", _fmt(sec.subtotal_cost, estimate.currency_code)]
        )
        t = Table(
            rows,
            colWidths=[22 * mm, 68 * mm, 16 * mm, 20 * mm, 26 * mm, 30 * mm],
            repeatRows=1,
        )
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), navy),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, border),
                    ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
                    ("BACKGROUND", (0, -1), (-1, -1), light_bg),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(t)

    b = estimate.breakdown
    story.append(Paragraph("Cost Summary", section_style))
    summary_rows = [
        ["Materials", _fmt(b.material_cost_total, estimate.currency_code)],
        ["Labor", _fmt(b.labor_cost_total, estimate.currency_code)],
        ["Equipment", _fmt(b.equipment_cost_total, estimate.currency_code)],
        ["Subcontracting", _fmt(b.subcontractor_cost_total, estimate.currency_code)],
        ["Other Direct Costs", _fmt(b.other_direct_cost_total, estimate.currency_code)],
        ["Total Direct Cost", _fmt(b.direct_cost, estimate.currency_code)],
        [f"Overhead ({b.overhead_percent:.2f}%)", _fmt(b.overhead_amount, estimate.currency_code)],
        [f"Contingency ({b.contingency_percent:.2f}%)", _fmt(b.contingency_amount, estimate.currency_code)],
        ["Pre-Tax Cost Subtotal", _fmt(b.pre_tax_total, estimate.currency_code)],
        [f"Profit ({b.profit_method.title()} {b.profit_percent:.2f}%)", _fmt(b.profit_amount, estimate.currency_code)],
        ["Selling Price Before Tax", _fmt(b.selling_price_before_tax, estimate.currency_code)],
        [
            f"Tax ({b.tax_percent:.2f}% on {b.tax_base})" if b.tax_applicable else "Tax (Excluded)",
            _fmt(b.tax_amount, estimate.currency_code),
        ],
        ["FINAL ESTIMATE TOTAL", _fmt(b.final_total, estimate.currency_code)],
    ]
    st = Table(summary_rows, colWidths=[112 * mm, 70 * mm])
    st.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, border),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("BACKGROUND", (0, 5), (-1, 5), light_bg),
                ("FONTNAME", (0, 5), (-1, 5), "Helvetica-Bold"),
                ("BACKGROUND", (0, 8), (-1, 8), light_bg),
                ("FONTNAME", (0, 8), (-1, 8), "Helvetica-Bold"),
                ("BACKGROUND", (0, -1), (-1, -1), navy),
                ("TEXTCOLOR", (0, -1), (-1, -1), colors.white),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(st)

    if estimate.notes:
        story.append(Paragraph("Notes", section_style))
        story.append(Paragraph(estimate.notes, normal_sm))

    if estimate.terms_and_conditions:
        story.append(Paragraph("Terms &amp; Conditions", section_style))
        story.append(Paragraph(estimate.terms_and_conditions, normal_sm))

    story.append(Spacer(1, 16))
    sig_table = Table(
        [
            ["Prepared By", "Reviewed By", "Approved By"],
            ["________________________", "________________________", "________________________"],
        ],
        colWidths=[60 * mm, 60 * mm, 62 * mm],
    )
    sig_table.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("TOPPADDING", (0, 1), (-1, 1), 16),
            ]
        )
    )
    story.append(sig_table)

    doc.build(story)
    return buf.getvalue()


def render_estimate_pdf_ar(
    *,
    company_name: str,
    estimate: EstimateDetailResponse,
) -> bytes:
    """Arabic RTL PDF exporter for BOQ Cost Estimates using bundled Noto Sans Arabic."""
    font_name = ensure_arabic_font()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"{estimate.estimate_number or 'Estimate'} - {estimate.title}",
    )

    navy = colors.HexColor("#0B172A")
    teal = colors.HexColor("#19B5A5")
    slate = colors.HexColor("#334155")
    light_bg = colors.HexColor("#F1F5F9")
    border = colors.HexColor("#CBD5E1")

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleArNavy",
        parent=styles["Heading1"],
        fontName=font_name,
        fontSize=15,
        textColor=navy,
        alignment=2,
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "SubArTeal",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=9,
        textColor=teal,
        alignment=2,
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "SecArHead",
        parent=styles["Heading3"],
        fontName=font_name,
        fontSize=11,
        textColor=navy,
        alignment=2,
        spaceBefore=10,
        spaceAfter=4,
    )
    normal_rtl = ParagraphStyle(
        "NormArSm",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=8.5,
        textColor=slate,
        alignment=2,
    )

    story: list = [
        Paragraph(shape_ar_xml(company_name), title_style),
        Paragraph(
            shape_ar_xml(
                f"مقايسة أعمال وتقدير تكاليف | {estimate.estimate_number or 'مسودة'} (مراجعة {estimate.revision_number})"
            ),
            subtitle_style,
        ),
    ]

    meta_data = [
        [shape_ar(estimate.status.upper()), shape_ar("الحالة"), shape_ar(estimate.title), shape_ar("عنوان التقدير")],
        [
            shape_ar(estimate.currency_code),
            shape_ar("العملة"),
            shape_ar(f"{estimate.project_code or ''} {estimate.project_name or ''}".strip() or "-"),
            shape_ar("المشروع"),
        ],
    ]
    mt = Table(meta_data, colWidths=[58 * mm, 28 * mm, 70 * mm, 26 * mm])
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

    for sec in estimate.sections:
        sec_title = f"{sec.section_code} — {sec.section_name}"
        story.append(Paragraph(shape_ar_xml(sec_title), section_style))
        rows: list = [[
            shape_ar("الإجمالي"),
            shape_ar("سعر الوحدة"),
            shape_ar("الكمية"),
            shape_ar("الوحدة"),
            shape_ar("البند"),
            shape_ar("الكود"),
        ]]
        for item in sec.items:
            rows.append(
                [
                    _fmt(item.total_cost),
                    _fmt(item.unit_cost),
                    f"{item.quantity:,.2f}",
                    shape_ar(item.unit_code or "-"),
                    Paragraph(shape_ar_xml(item.description), normal_rtl),
                    shape_ar(item.item_code or "-"),
                ]
            )
        rows.append(
            [_fmt(sec.subtotal_cost, estimate.currency_code), "", "", "", shape_ar("إجمالي القسم"), ""]
        )
        it = Table(rows, colWidths=[30 * mm, 26 * mm, 20 * mm, 16 * mm, 68 * mm, 22 * mm], repeatRows=1)
        it.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), navy),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("BACKGROUND", (0, -1), (-1, -1), light_bg),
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

    story.append(Paragraph(shape_ar_xml("الملخص المالي"), section_style))
    b = estimate.breakdown
    sum_rows = [
        [_fmt(b.material_cost_total, estimate.currency_code), shape_ar("المواد")],
        [_fmt(b.labor_cost_total, estimate.currency_code), shape_ar("العمالة")],
        [_fmt(b.equipment_cost_total, estimate.currency_code), shape_ar("المعدات")],
        [_fmt(b.subcontractor_cost_total, estimate.currency_code), shape_ar("مقاولي الباطن")],
        [_fmt(b.other_direct_cost_total, estimate.currency_code), shape_ar("تكاليف مباشرة أخرى")],
        [_fmt(b.direct_cost, estimate.currency_code), shape_ar("التكلفة المباشرة")],
        [_fmt(b.overhead_amount, estimate.currency_code), shape_ar("المصروفات غير المباشرة")],
        [_fmt(b.contingency_amount, estimate.currency_code), shape_ar("احتياطي الطوارئ")],
        [_fmt(b.profit_amount, estimate.currency_code), shape_ar("هامش الربح")],
        [_fmt(b.tax_amount, estimate.currency_code), shape_ar("الضريبة")],
        [_fmt(b.final_total, estimate.currency_code), shape_ar("الإجمالي النهائي")],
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

    if estimate.notes:
        story.append(Paragraph(shape_ar_xml("ملاحظات"), section_style))
        story.append(Paragraph(shape_ar_xml(estimate.notes), normal_rtl))

    if estimate.terms_and_conditions:
        story.append(Paragraph(shape_ar_xml("الشروط والأحكام"), section_style))
        story.append(Paragraph(shape_ar_xml(estimate.terms_and_conditions), normal_rtl))

    story.append(Spacer(1, 16))
    sig_table = Table(
        [
            [shape_ar("اعتماد"), shape_ar("مراجعة"), shape_ar("إعداد")],
            ["________________________", "________________________", "________________________"],
        ],
        colWidths=[60 * mm, 60 * mm, 62 * mm],
    )
    sig_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TOPPADDING", (0, 1), (-1, 1), 16),
            ]
        )
    )
    story.append(sig_table)

    doc.build(story)
    return buf.getvalue()
