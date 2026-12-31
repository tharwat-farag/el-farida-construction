"""Tests for Arabic RTL PDF export (BOQ Estimates & Quotations)."""

from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from app.services.estimation_pdf import render_estimate_pdf_ar
from app.services.pdf_arabic import ensure_arabic_font, shape_ar, shape_ar_xml
from app.services.quotations_pdf import render_quotation_pdf_ar


def test_arabic_shaping_helper_and_font_registration() -> None:
    font_name = ensure_arabic_font()
    assert font_name == "NotoSansArabic"
    assert shape_ar("ABC-123") == "ABC-123"
    shaped = shape_ar("الفريدة كونستراكشن")
    assert shaped != ""
    assert "&lt;" in shape_ar_xml("شركة <أ> & ب")


def test_render_estimate_pdf_ar_produces_valid_pdf() -> None:
    est = SimpleNamespace(
        estimate_number="EST-0001",
        revision_number=1,
        title="مقايسة أعمال خرسانة",
        status="draft",
        project_code="PRJ-001",
        project_name="برج الفريدة",
        currency_code="EGP",
        sections=[
            SimpleNamespace(
                section_code="SEC-1",
                section_name="أعمال الخرسانة",
                subtotal_cost=Decimal("130000.00"),
                items=[
                    SimpleNamespace(
                        item_code="ITM-1",
                        description="خرسانة مسلحة للأساسات",
                        unit_code="م3",
                        quantity=Decimal("100.00"),
                        unit_cost=Decimal("1300.00"),
                        total_cost=Decimal("130000.00"),
                    )
                ],
            )
        ],
        breakdown=SimpleNamespace(
            material_cost_total=Decimal("100000.00"),
            labor_cost_total=Decimal("20000.00"),
            equipment_cost_total=Decimal("10000.00"),
            subcontractor_cost_total=Decimal("0.00"),
            other_direct_cost_total=Decimal("0.00"),
            direct_cost=Decimal("130000.00"),
            overhead_amount=Decimal("6500.00"),
            contingency_amount=Decimal("3900.00"),
            profit_amount=Decimal("14040.00"),
            tax_amount=Decimal("19656.00"),
            final_total=Decimal("174096.00"),
        ),
        notes="ملاحظة تجريبية للطباعة",
        terms_and_conditions="الأسعار سارية لمدة 30 يوماً",
    )
    pdf_bytes = render_estimate_pdf_ar(company_name="الفريدة كونستراكشن", estimate=est)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1000


def test_render_quotation_pdf_ar_produces_valid_pdf() -> None:
    qt = SimpleNamespace(
        quotation_number="QT-0001",
        current_revision_number=1,
        title="عرض سعر أعمال تشطيبات",
        status="draft",
        customer_name="شركة النيل للتطوير",
        project_code="PRJ-001",
        project_name="برج الفريدة",
        valid_until=date.today(),
        terms_and_conditions="الدفع على دفعات حسب المستخلصات",
        current_revision=SimpleNamespace(
            revision_number=1,
            currency_code="EGP",
            subtotal=Decimal("50000.00"),
            discount_type="percent",
            discount_amount=Decimal("2500.00"),
            additional_costs=Decimal("0.00"),
            tax_applicable=True,
            tax_percent=Decimal("14.00"),
            tax_amount=Decimal("6650.00"),
            total_amount=Decimal("54150.00"),
        ),
        items=[
            SimpleNamespace(
                item_code="Q-1",
                description="أعمال دهانات داخلية",
                is_optional=False,
                unit_label="م2",
                quantity=Decimal("250.00"),
                unit_price=Decimal("200.00"),
                line_total=Decimal("50000.00"),
            )
        ],
    )
    pdf_bytes = render_quotation_pdf_ar(company_name="الفريدة كونستراكشن", quotation=qt)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1000
