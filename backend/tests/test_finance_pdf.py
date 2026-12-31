"""Tests for Arabic (RTL) & English (LTR) Finance PDF exports."""

from datetime import date
from decimal import Decimal
import uuid

from fastapi.testclient import TestClient

from app.schemas.finance import (
    StatementSummaryResponse,
    TrialBalanceResponse,
    TrialBalanceRow,
)
from app.services.finance_pdf import (
    render_statements_summary_pdf,
    render_trial_balance_pdf,
)
from tests.test_material_requests import _register_and_create_company


def test_finance_trial_balance_pdf_ar_and_en() -> None:
    report = TrialBalanceResponse(
        base_currency_code="EGP",
        from_date=date(2026, 1, 1),
        to_date=date(2026, 12, 31),
        total_debit=Decimal("50000.00"),
        total_credit=Decimal("50000.00"),
        is_balanced=True,
        rows=[
            TrialBalanceRow(
                account_id=uuid.uuid4(),
                account_code="1010",
                account_name_en="Cash on Hand",
                account_name_ar="الصندوق الرئيسي",
                category="asset",
                total_debit=Decimal("50000.00"),
                total_credit=Decimal("0.00"),
                balance=Decimal("50000.00"),
            ),
            TrialBalanceRow(
                account_id=uuid.uuid4(),
                account_code="4010",
                account_name_en="Contracting Revenue",
                account_name_ar="إيرادات المقاولات",
                category="revenue",
                total_debit=Decimal("0.00"),
                total_credit=Decimal("50000.00"),
                balance=Decimal("-50000.00"),
            ),
        ],
    )
    ar_bytes = render_trial_balance_pdf(
        company_name="الفريدة كونستراكشن", report=report, lang="ar"
    )
    en_bytes = render_trial_balance_pdf(
        company_name="EL FARIDA CONSTRUCTION", report=report, lang="en"
    )
    assert ar_bytes.startswith(b"%PDF-") and len(ar_bytes) > 1000
    assert en_bytes.startswith(b"%PDF-") and len(en_bytes) > 1000


def test_finance_statements_pdf_ar_and_en() -> None:
    report = StatementSummaryResponse(
        base_currency_code="EGP",
        from_date=date(2026, 1, 1),
        to_date=date(2026, 12, 31),
        total_revenue=Decimal("120000.00"),
        total_expenses=Decimal("80000.00"),
        net_income=Decimal("40000.00"),
        total_assets=Decimal("200000.00"),
        total_liabilities=Decimal("60000.00"),
        total_equity=Decimal("140000.00"),
        is_balance_sheet_balanced=True,
    )
    ar_bytes = render_statements_summary_pdf(
        company_name="الفريدة كونستراكشن", report=report, lang="ar"
    )
    en_bytes = render_statements_summary_pdf(
        company_name="EL FARIDA CONSTRUCTION", report=report, lang="en"
    )
    assert ar_bytes.startswith(b"%PDF-") and len(ar_bytes) > 1000
    assert en_bytes.startswith(b"%PDF-") and len(en_bytes) > 1000


def test_finance_pdf_endpoints_return_valid_pdf_bytes(client: TestClient) -> None:
    headers, _company_id = _register_and_create_company(
        client, "finpdf@example.com", "Finance PDF User", "FINPDF"
    )
    for path in (
        "/api/v1/finance/reports/trial-balance/pdf?lang=ar",
        "/api/v1/finance/reports/trial-balance/pdf?lang=en",
        "/api/v1/finance/reports/statements/pdf?lang=ar",
        "/api/v1/finance/reports/statements/pdf?lang=en",
    ):
        resp = client.get(path, headers=headers)
        assert resp.status_code == 200, resp.text
        assert resp.headers["content-type"] == "application/pdf"
        assert resp.content.startswith(b"%PDF-")


def test_reversed_journal_nets_to_zero_in_trial_balance_and_statements(
    client: TestClient,
) -> None:
    """Regression test for reversed JE + posted reversal pair (ELFARIDA-DEMO bug)."""
    headers, _company_id = _register_and_create_company(
        client, "finrev@example.com", "Finance Reversal User", "FINREV"
    )
    assert (
        client.post("/api/v1/finance/accounts/seed", headers=headers).status_code
        == 200
    )
    accts = {
        a["code"]: a["id"]
        for a in client.get("/api/v1/finance/accounts", headers=headers).json()
    }

    def post_je(desc: str, lines: list[dict]) -> str:
        je = client.post(
            "/api/v1/finance/journals",
            headers=headers,
            json={
                "journal_date": "2026-12-01",
                "description": desc,
                "currency_code": "EGP",
                "lines": lines,
            },
        )
        assert je.status_code == 201, je.text
        jid = je.json()["id"]
        p = client.post(f"/api/v1/finance/journals/{jid}/post", headers=headers)
        assert p.status_code == 200, p.text
        return jid

    # JE-1: Capital contribution 12,750,000
    post_je(
        "Opening capital",
        [
            {"account_id": accts["1110"], "debit": "12750000.00"},
            {"account_id": accts["3100"], "credit": "12750000.00"},
        ],
    )
    # JE-2: Accrual 85,000 -> reversed!
    je2_id = post_je(
        "Duplicate accrual",
        [
            {"account_id": accts["5100"], "debit": "85000.00"},
            {"account_id": accts["2100"], "credit": "85000.00"},
        ],
    )
    rev = client.post(
        f"/api/v1/finance/journals/{je2_id}/reverse",
        headers=headers,
        json={"reason": "Duplicate accrual reversal"},
    )
    assert rev.status_code == 200, rev.text

    # JE-3: Actual expense 42,000
    post_je(
        "Month-end depreciation",
        [
            {"account_id": accts["5100"], "debit": "42000.00"},
            {"account_id": accts["1110"], "credit": "42000.00"},
        ],
    )

    tb = client.get("/api/v1/finance/reports/trial-balance", headers=headers).json()
    assert tb["is_balanced"] is True
    by_code = {r["account_code"]: Decimal(r["balance"]) for r in tb["rows"]}
    assert by_code["1110"] == Decimal("12708000.0000")
    assert by_code["2100"] == Decimal("0.0000")
    assert by_code["3100"] == Decimal("12750000.0000")
    assert by_code["5100"] == Decimal("42000.0000")

    stmt = client.get("/api/v1/finance/reports/statements", headers=headers).json()
    assert Decimal(stmt["total_revenue"]) == Decimal("0.0000")
    assert Decimal(stmt["total_expenses"]) == Decimal("42000.0000")
    assert Decimal(stmt["net_income"]) == Decimal("-42000.0000")
    assert Decimal(stmt["total_assets"]) == Decimal("12708000.0000")
    assert Decimal(stmt["total_liabilities"]) == Decimal("0.0000")
    assert Decimal(stmt["total_equity"]) == Decimal("12750000.0000")
    assert stmt["is_balance_sheet_balanced"] is True

    # Large totals render cleanly in Arabic Trial Balance PDF
    ar_tb_pdf = client.get(
        "/api/v1/finance/reports/trial-balance/pdf?lang=ar", headers=headers
    )
    assert ar_tb_pdf.status_code == 200
    assert ar_tb_pdf.content.startswith(b"%PDF-")
