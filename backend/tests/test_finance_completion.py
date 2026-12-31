from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient


def _setup(client: TestClient, email: str, code: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": "Finance Ext User"},
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}
    comp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={"code": code, "name_en": f"Company {code}", "base_currency_code": "EGP"},
    )
    assert comp.status_code == 201, comp.text
    return headers


def test_auto_journal_posting_idempotency_and_detailed_reports(client: TestClient) -> None:
    headers = _setup(client, "finext1@example.com", "FINEXT1")

    # Seed COA
    accts_resp = client.post("/api/v1/finance/accounts/seed", headers=headers)
    assert accts_resp.status_code == 200, accts_resp.text
    accts = {a["code"]: a for a in accts_resp.json()}

    # Account mappings resolve automatically from seeded codes
    maps = client.get("/api/v1/finance/account-mappings", headers=headers)
    assert maps.status_code == 200, maps.text
    assert maps.json()["ar_account_id"] == accts["1200"]["id"]
    assert maps.json()["ap_account_id"] == accts["2100"]["id"]

    # Create customer, supplier, project, tax rate
    cust = client.post(
        "/api/v1/customers", headers=headers,
        json={"name": "Horizon Dev", "customer_type": "corporate"},
    )
    assert cust.status_code == 201, cust.text
    cust_id = cust.json()["id"]

    sup = client.post(
        "/api/v1/suppliers", headers=headers,
        json={"code": "SUP-1", "name": "Steel Co"},
    )
    assert sup.status_code == 201, sup.text
    sup_id = sup.json()["id"]

    proj = client.post(
        "/api/v1/projects", headers=headers,
        json={"name": "Tower A", "activity": "contracting", "customer_id": cust_id, "currency_code": "EGP", "budget_amount": "50000.00"},
    )
    assert proj.status_code == 201, proj.text
    proj_id = proj.json()["id"]

    tax = client.post(
        "/api/v1/finance/tax-rates", headers=headers,
        json={"code": "VAT14", "name_en": "Tax 14%", "rate_percent": "14.0000"},
    )
    assert tax.status_code == 201, tax.text
    tax_id = tax.json()["id"]

    # Create & auto-post customer invoice
    inv = client.post(
        "/api/v1/finance/invoices", headers=headers,
        json={
            "customer_id": cust_id, "project_id": proj_id,
            "invoice_date": str(date.today()), "due_date": str(date.today()),
            "currency_code": "EGP",
            "lines": [{"description": "Milestone 1", "quantity": "1", "unit_price": "10000.00", "tax_rate_id": tax_id}],
        },
    )
    assert inv.status_code == 201, inv.text
    inv_id = inv.json()["id"]

    je1 = client.post(f"/api/v1/finance/invoices/{inv_id}/post", headers=headers, json={})
    assert je1.status_code == 200, je1.text
    assert je1.json()["status"] == "posted"
    assert Decimal(je1.json()["total_debit"]) == Decimal("11400.0000")

    # Idempotency: posting again returns the exact same journal
    je1_dup = client.post(f"/api/v1/finance/invoices/{inv_id}/post", headers=headers, json={})
    assert je1_dup.status_code == 200
    assert je1_dup.json()["id"] == je1.json()["id"]

    # Create & auto-post supplier bill
    bill = client.post(
        "/api/v1/finance/supplier-bills", headers=headers,
        json={
            "supplier_id": sup_id, "project_id": proj_id,
            "bill_date": str(date.today()), "due_date": str(date.today()),
            "currency_code": "EGP",
            "lines": [{"description": "Rebar", "quantity": "1", "unit_price": "3000.00", "tax_rate_id": tax_id}],
        },
    )
    assert bill.status_code == 201, bill.text
    bill_id = bill.json()["id"]
    je_bill = client.post(f"/api/v1/finance/supplier-bills/{bill_id}/post", headers=headers, json={})
    assert je_bill.status_code == 200, je_bill.text
    assert Decimal(je_bill.json()["total_credit"]) == Decimal("3420.0000")

    # Create incoming payment & auto-post
    pmt = client.post(
        "/api/v1/finance/payments", headers=headers,
        json={"direction": "incoming", "customer_id": cust_id, "project_id": proj_id, "amount": "5000.00", "currency_code": "EGP", "payment_method": "cash"},
    )
    assert pmt.status_code == 201, pmt.text
    je_pmt = client.post(f"/api/v1/finance/payments/{pmt.json()['id']}/post", headers=headers, json={})
    assert je_pmt.status_code == 200, je_pmt.text

    # Create expense & auto-post
    exp = client.post(
        "/api/v1/finance/expenses", headers=headers,
        json={"project_id": proj_id, "amount": "1000.00", "currency_code": "EGP", "description": "Site transport"},
    )
    assert exp.status_code == 201, exp.text
    je_exp = client.post(f"/api/v1/finance/expenses/{exp.json()['id']}/post", headers=headers, json={})
    assert je_exp.status_code == 200, je_exp.text

    # Create, approve, and revise budget
    bdg = client.post(
        "/api/v1/finance/budgets", headers=headers,
        json={"name_en": "Tower A Budget", "budget_type": "project", "project_id": proj_id, "currency_code": "EGP", "lines": [{"description": "Direct Costs", "planned_amount": "20000.00"}]},
    )
    assert bdg.status_code == 201, bdg.text
    bdg_id = bdg.json()["id"]
    assert client.post(f"/api/v1/finance/budgets/{bdg_id}/approve", headers=headers).status_code == 200
    rev = client.post(
        f"/api/v1/finance/budgets/{bdg_id}/revise", headers=headers,
        json={"reason": "Scope update", "lines": [{"description": "Direct Costs", "planned_amount": "25000.00"}]},
    )
    assert rev.status_code == 201, rev.text
    assert rev.json()["version_number"] == 2
    assert Decimal(rev.json()["total_amount"]) == Decimal("25000.0000")

    # 1. General Ledger on AR (1200): DR 11400, CR 5000 -> closing 6400
    gl = client.get(f"/api/v1/finance/reports/general-ledger?account_id={accts['1200']['id']}", headers=headers)
    assert gl.status_code == 200, gl.text
    assert Decimal(gl.json()["closing_balance"]) == Decimal("6400.0000")
    assert len(gl.json()["lines"]) == 2

    # 2. Cash Flow Statement
    cf = client.get("/api/v1/finance/reports/cash-flow", headers=headers)
    assert cf.status_code == 200, cf.text
    assert Decimal(cf.json()["cash_inflows"]) == Decimal("5000.0000")

    # 3. Project Profitability
    pp = client.get(f"/api/v1/finance/reports/project-profitability?project_id={proj_id}", headers=headers)
    assert pp.status_code == 200, pp.text
    row = pp.json()["projects"][0]
    assert Decimal(row["invoiced_revenue"]) == Decimal("11400.0000")
    assert Decimal(row["cash_collected"]) == Decimal("5000.0000")
    assert Decimal(row["actual_cost"]) == Decimal("4420.0000")

    # 4. Budget vs Actual
    bva = client.get(f"/api/v1/finance/reports/budget-vs-actual?budget_id={rev.json()['id']}", headers=headers)
    assert bva.status_code == 200, bva.text
    assert Decimal(bva.json()["rows"][0]["actual_spent"]) == Decimal("1000.0000")

    # 5. Tax Summary
    ts = client.get("/api/v1/finance/reports/tax-summary", headers=headers)
    assert ts.status_code == 200, ts.text
    assert Decimal(ts.json()["total_output_tax"]) == Decimal("1400.0000")
    assert Decimal(ts.json()["total_input_tax"]) == Decimal("420.0000")
    assert Decimal(ts.json()["net_tax_position"]) == Decimal("980.0000")

    # Trial balance must still be perfectly balanced across ALL auto-posted entries
    tb = client.get("/api/v1/finance/reports/trial-balance", headers=headers)
    assert tb.status_code == 200, tb.text
    assert tb.json()["is_balanced"] is True
