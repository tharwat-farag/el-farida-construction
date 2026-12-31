from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient


def _register_and_create_company(client: TestClient, email: str, code: str) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": "Finance Admin"},
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["tokens"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    comp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={"code": code, "name_en": f"Company {code}", "base_currency_code": "EGP"},
    )
    assert comp.status_code == 201, comp.text
    company_id = comp.json()["id"]
    return headers, company_id


def test_finance_accounting_end_to_end_flow(client: TestClient) -> None:
    headers, _cid = _register_and_create_company(client, "fin1@example.com", "FINCO1")

    # 1. Seed default Chart of Accounts
    seeded = client.post("/api/v1/finance/accounts/seed", headers=headers)
    assert seeded.status_code == 200, seeded.text
    accts = {a["code"]: a for a in seeded.json()}
    assert "1100" in accts and "4100" in accts

    # 2. Create Fiscal Year with 12 monthly periods
    fy = client.post(
        "/api/v1/finance/periods/fiscal-years",
        headers=headers,
        json={
            "code": "FY2026",
            "name_en": "Fiscal Year 2026",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "generate_monthly_periods": True,
        },
    )
    assert fy.status_code == 201, fy.text
    periods = fy.json()["periods"]
    assert len(periods) == 12
    dec_period_id = periods[-1]["id"]

    # 3. Create balanced journal entry & post it
    je = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "journal_date": "2026-12-10",
            "description": "Contracting advance receipt",
            "currency_code": "EGP",
            "idempotency_key": "je-test-001",
            "lines": [
                {"account_id": accts["1100"]["id"], "debit": "10000.00", "credit": "0"},
                {"account_id": accts["4100"]["id"], "debit": "0", "credit": "10000.00"},
            ],
        },
    )
    assert je.status_code == 201, je.text
    je_id = je.json()["id"]
    assert je.json()["status"] == "draft"

    posted = client.post(f"/api/v1/finance/journals/{je_id}/post", headers=headers)
    assert posted.status_code == 200, posted.text
    assert posted.json()["status"] == "posted"

    # Idempotency check: duplicate create returns same journal
    je_dup = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "journal_date": "2026-12-10",
            "description": "Contracting advance receipt",
            "currency_code": "EGP",
            "idempotency_key": "je-test-001",
            "lines": [
                {"account_id": accts["1100"]["id"], "debit": "10000.00", "credit": "0"},
                {"account_id": accts["4100"]["id"], "debit": "0", "credit": "10000.00"},
            ],
        },
    )
    assert je_dup.status_code == 201
    assert je_dup.json()["id"] == je_id

    # 4. Trial Balance & Statements must reconcile
    tb = client.get("/api/v1/finance/reports/trial-balance", headers=headers)
    assert tb.status_code == 200, tb.text
    assert tb.json()["is_balanced"] is True
    assert Decimal(tb.json()["total_debit"]) == Decimal("10000.0000")

    stmt = client.get("/api/v1/finance/reports/statements", headers=headers)
    assert stmt.status_code == 200, stmt.text
    assert stmt.json()["is_balance_sheet_balanced"] is True
    assert Decimal(stmt.json()["net_income"]) == Decimal("10000.0000")

    # 5. Reverse posted journal
    rev = client.post(
        f"/api/v1/finance/journals/{je_id}/reverse",
        headers=headers,
        json={"reversal_date": "2026-12-15", "reason": "Test reversal entry"},
    )
    assert rev.status_code == 200, rev.text
    assert rev.json()["reversal_of_id"] == je_id

    # 6. Reject posting an unbalanced journal
    bad = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "journal_date": "2026-12-10",
            "description": "Unbalanced",
            "currency_code": "EGP",
            "lines": [
                {"account_id": accts["1100"]["id"], "debit": "500.00", "credit": "0"},
                {"account_id": accts["4100"]["id"], "debit": "0", "credit": "400.00"},
            ],
        },
    )
    assert bad.status_code == 201
    bad_post = client.post(f"/api/v1/finance/journals/{bad.json()['id']}/post", headers=headers)
    assert bad_post.status_code == 400

    # 7. Close period blocks new journal in that period
    closed = client.post(f"/api/v1/finance/periods/{dec_period_id}/close", headers=headers)
    assert closed.status_code == 200, closed.text
    blocked = client.post(
        "/api/v1/finance/journals",
        headers=headers,
        json={
            "journal_date": "2026-12-20",
            "description": "Blocked in closed period",
            "currency_code": "EGP",
            "lines": [
                {"account_id": accts["1100"]["id"], "debit": "100.00", "credit": "0"},
                {"account_id": accts["4100"]["id"], "debit": "0", "credit": "100.00"},
            ],
        },
    )
    assert blocked.status_code == 409

    # 8. Reopen period with reason succeeds
    reopened = client.post(
        f"/api/v1/finance/periods/{dec_period_id}/reopen",
        headers=headers,
        json={"reason": "Month-end audit adjustment"},
    )
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["status"] == "open"


def test_finance_ar_invoice_payment_allocation_and_dashboard(client: TestClient) -> None:
    headers, _cid = _register_and_create_company(client, "fin2@example.com", "FINCO2")
    client.post("/api/v1/finance/accounts/seed", headers=headers)

    cust = client.post(
        "/api/v1/customers",
        headers=headers,
        json={"name": "ACME Dev Client", "customer_type": "corporate"},
    )
    assert cust.status_code == 201, cust.text
    cust_id = cust.json()["id"]

    tax = client.post(
        "/api/v1/finance/tax-rates",
        headers=headers,
        json={"code": "VAT14", "name_en": "Sample Tax 14%", "rate_percent": "14.0000", "is_inclusive": False},
    )
    assert tax.status_code == 201, tax.text
    tax_id = tax.json()["id"]

    inv = client.post(
        "/api/v1/finance/invoices",
        headers=headers,
        json={
            "customer_id": cust_id,
            "invoice_date": str(date.today()),
            "due_date": str(date.today()),
            "currency_code": "EGP",
            "lines": [
                {
                    "description": "Progress Billing #1",
                    "quantity": "1",
                    "unit_price": "1000.00",
                    "discount_amount": "0",
                    "tax_rate_id": tax_id,
                }
            ],
        },
    )
    assert inv.status_code == 201, inv.text
    inv_id = inv.json()["id"]
    assert Decimal(inv.json()["total_amount"]) == Decimal("1140.0000")

    appr = client.post(f"/api/v1/finance/invoices/{inv_id}/approve", headers=headers)
    assert appr.status_code == 200, appr.text

    pmt = client.post(
        "/api/v1/finance/payments",
        headers=headers,
        json={
            "direction": "incoming",
            "customer_id": cust_id,
            "amount": "500.00",
            "currency_code": "EGP",
            "payment_method": "bank_transfer",
        },
    )
    assert pmt.status_code == 201, pmt.text
    pmt_id = pmt.json()["id"]

    alloc = client.post(
        f"/api/v1/finance/payments/{pmt_id}/allocate",
        headers=headers,
        json={"target_type": "customer_invoice", "target_id": inv_id, "allocated_amount": "500.00"},
    )
    assert alloc.status_code == 201, alloc.text

    # Over-allocation rejected
    over = client.post(
        f"/api/v1/finance/payments/{pmt_id}/allocate",
        headers=headers,
        json={"target_type": "customer_invoice", "target_id": inv_id, "allocated_amount": "100.00"},
    )
    assert over.status_code == 409

    dash = client.get("/api/v1/finance/dashboard", headers=headers)
    assert dash.status_code == 200, dash.text
    assert Decimal(dash.json()["total_receivables"]) == Decimal("640.0000")

    aging = client.get("/api/v1/finance/reports/receivables-aging", headers=headers)
    assert aging.status_code == 200, aging.text
    assert Decimal(aging.json()["total_outstanding"]) == Decimal("640.0000")
