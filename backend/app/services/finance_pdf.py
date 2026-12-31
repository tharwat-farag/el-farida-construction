"""Arabic (RTL) & English (LTR) PDF exporters for Finance reports using ReportLab."""

from __future__ import annotations

import io
from decimal import Decimal

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.finance import StatementSummaryResponse, TrialBalanceResponse
from app.services.pdf_arabic import ensure_arabic_font, shape_ar, shape_ar_xml

NAVY = colors.HexColor("#0B172A")
TEAL = colors.HexColor("#19B5A5")
SLATE = colors.HexColor("#334155")
LIGHT_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")


def _fmt(val: Decimal | None, currency: str = "") -> str:
    if val is None:
        return "0.00"
    s = f"{val:,.2f}"
    return f"{currency} {s}".strip() if currency else s


def render_trial_balance_pdf(
    *,
    company_name: str,
    report: TrialBalanceResponse,
    lang: str = "en",
) -> bytes:
    is_ar = lang.lower() == "ar"
    font_name = ensure_arabic_font() if is_ar else "Helvetica"
    bold_font = font_name if is_ar else "Helvetica-Bold"
    align = 2 if is_ar else 0
    t_align = "RIGHT" if is_ar else "LEFT"
    tr = shape_ar if is_ar else (lambda v: "" if v is None else str(v))
    tx = shape_ar_xml if is_ar else (lambda v: "" if v is None else str(v))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title="Trial Balance" if not is_ar else "ميزان المراجعة",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TBTitle", parent=styles["Heading1"], fontName=bold_font, fontSize=15, textColor=NAVY, alignment=align, spaceAfter=3)
    sub_style = ParagraphStyle("TBSub", parent=styles["Normal"], fontName=font_name, fontSize=9, textColor=TEAL, alignment=align, spaceAfter=10)

    period_txt = f"{report.from_date or '—'} → {report.to_date or '—'}"
    subtitle = (
        f"ميزان المراجعة | العملة: {report.base_currency_code} | الفترة: {period_txt}"
        if is_ar
        else f"TRIAL BALANCE  |  Currency: {report.base_currency_code}  |  Period: {period_txt}"
    )
    story: list = [
        Paragraph(tx(company_name), title_style),
        Paragraph(tx(subtitle), sub_style),
    ]

    status_txt = (
        ("متوازن" if report.is_balanced else "غير متوازن")
        if is_ar
        else ("BALANCED" if report.is_balanced else "UNBALANCED")
    )
    if is_ar:
        rows: list = [[
            tr("الرصيد"),
            tr("دائن"),
            tr("مدين"),
            tr("الفئة"),
            tr("اسم الحساب"),
            tr("الكود"),
        ]]
        for r in report.rows:
            rows.append([
                _fmt(r.balance),
                _fmt(r.total_credit),
                _fmt(r.total_debit),
                tr(r.category),
                tr(r.account_name_ar or r.account_name_en),
                tr(r.account_code),
            ])
        rows.append([
            tr(status_txt),
            _fmt(report.total_credit),
            _fmt(report.total_debit),
            "",
            tr(f"الإجمالي ({report.base_currency_code})"),
            "",
        ])
        col_widths = [30 * mm, 30 * mm, 30 * mm, 22 * mm, 52 * mm, 18 * mm]
    else:
        rows = [["Code", "Account", "Category", "Debit", "Credit", "Balance"]]
        for r in report.rows:
            rows.append([
                r.account_code,
                r.account_name_en,
                r.category,
                _fmt(r.total_debit),
                _fmt(r.total_credit),
                _fmt(r.balance),
            ])
        rows.append([
            "",
            f"TOTAL ({report.base_currency_code})",
            "",
            _fmt(report.total_debit),
            _fmt(report.total_credit),
            status_txt,
        ])
        col_widths = [18 * mm, 52 * mm, 22 * mm, 30 * mm, 30 * mm, 30 * mm]

    tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("BACKGROUND", (0, -1), (-1, -1), LIGHT_BG),
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTNAME", (0, 0), (-1, 0), bold_font),
                ("FONTNAME", (0, -1), (-1, -1), bold_font),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
                ("ALIGN", (0, 0), (-1, -1), t_align),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(tbl)
    doc.build(story)
    return buf.getvalue()


def render_statements_summary_pdf(
    *,
    company_name: str,
    report: StatementSummaryResponse,
    lang: str = "en",
) -> bytes:
    is_ar = lang.lower() == "ar"
    font_name = ensure_arabic_font() if is_ar else "Helvetica"
    bold_font = font_name if is_ar else "Helvetica-Bold"
    align = 2 if is_ar else 0
    t_align = "RIGHT" if is_ar else "LEFT"
    tr = shape_ar if is_ar else (lambda v: "" if v is None else str(v))
    tx = shape_ar_xml if is_ar else (lambda v: "" if v is None else str(v))

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title="Financial Statements" if not is_ar else "القوائم المالية",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("FSTitle", parent=styles["Heading1"], fontName=bold_font, fontSize=15, textColor=NAVY, alignment=align, spaceAfter=3)
    sub_style = ParagraphStyle("FSSub", parent=styles["Normal"], fontName=font_name, fontSize=9, textColor=TEAL, alignment=align, spaceAfter=10)
    sec_style = ParagraphStyle("FSSec", parent=styles["Heading3"], fontName=bold_font, fontSize=11, textColor=NAVY, alignment=align, spaceBefore=10, spaceAfter=4)

    period_txt = f"{report.from_date or '—'} → {report.to_date or '—'}"
    subtitle = (
        f"ملخص القوائم المالية | العملة: {report.base_currency_code} | الفترة: {period_txt}"
        if is_ar
        else f"FINANCIAL STATEMENTS SUMMARY  |  Currency: {report.base_currency_code}  |  Period: {period_txt}"
    )
    story: list = [
        Paragraph(tx(company_name), title_style),
        Paragraph(tx(subtitle), sub_style),
    ]

    story.append(Paragraph(tx("قائمة الدخل" if is_ar else "Income Statement"), sec_style))
    cc = report.base_currency_code
    if is_ar:
        inc_rows = [
            [_fmt(report.total_revenue, cc), tr("إجمالي الإيرادات")],
            [_fmt(report.total_expenses, cc), tr("إجمالي المصروفات")],
            [_fmt(report.net_income, cc), tr("صافي الدخل")],
        ]
        col_widths = [70 * mm, 112 * mm]
    else:
        inc_rows = [
            ["Total Revenue", _fmt(report.total_revenue, cc)],
            ["Total Expenses", _fmt(report.total_expenses, cc)],
            ["Net Income", _fmt(report.net_income, cc)],
        ]
        col_widths = [112 * mm, 70 * mm]
    inc_tbl = Table(inc_rows, colWidths=col_widths)
    inc_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTNAME", (0, -1), (-1, -1), bold_font),
                ("BACKGROUND", (0, -1), (-1, -1), NAVY),
                ("TEXTCOLOR", (0, -1), (-1, -1), colors.white),
                ("ALIGN", (0, 0), (-1, -1), t_align),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(inc_tbl)
    story.append(Spacer(1, 10))

    story.append(Paragraph(tx("الميزانية العمومية" if is_ar else "Balance Sheet"), sec_style))
    bs_status = (
        ("متوازنة" if report.is_balance_sheet_balanced else "غير متوازنة")
        if is_ar
        else ("BALANCED" if report.is_balance_sheet_balanced else "UNBALANCED")
    )
    equity_with_ni = report.total_equity + report.net_income
    if is_ar:
        bs_rows = [
            [_fmt(report.total_assets, cc), tr("إجمالي الأصول")],
            [_fmt(report.total_liabilities, cc), tr("إجمالي الالتزامات")],
            [_fmt(report.total_equity, cc), tr("حقوق الملكية (قبل صافي الدخل)")],
            [_fmt(report.net_income, cc), tr("صافي دخل الفترة")],
            [_fmt(equity_with_ni, cc), tr("إجمالي حقوق الملكية شامل صافي الدخل")],
            [_fmt(report.total_liabilities + equity_with_ni, cc), tr("إجمالي الالتزامات + حقوق الملكية")],
            [tr(bs_status), tr("حالة التوازن")],
        ]
    else:
        bs_rows = [
            ["Total Assets", _fmt(report.total_assets, cc)],
            ["Total Liabilities", _fmt(report.total_liabilities, cc)],
            ["Owner Equity (before Net Income)", _fmt(report.total_equity, cc)],
            ["Current-Period Net Income", _fmt(report.net_income, cc)],
            ["Total Equity (incl. Net Income)", _fmt(equity_with_ni, cc)],
            ["Total Liabilities + Total Equity", _fmt(report.total_liabilities + equity_with_ni, cc)],
            ["Balance Status", bs_status],
        ]
    bs_tbl = Table(bs_rows, colWidths=col_widths)
    bs_tbl.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTNAME", (0, -1), (-1, -1), bold_font),
                ("BACKGROUND", (0, -1), (-1, -1), LIGHT_BG),
                ("ALIGN", (0, 0), (-1, -1), t_align),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(bs_tbl)

    doc.build(story)
    return buf.getvalue()
