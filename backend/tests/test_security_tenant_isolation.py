"""Phase 12 — Cross-tenant isolation & bank transaction auto-posting security tests."""

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient


def _register_company(client: TestClient, email: str, code: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": f"Owner {code}"},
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


def test_cross_tenant_isolation_and_bank_tx_auto_posting(client: TestClient) -> None:
    h_a = _register_company(client, "tenant_a_p12@example.com", "P12COA")
    h_b = _register_company(client, "tenant_b_p12@example.com", "P12COB")

    # Seed COA for both companies
    assert client.post("/api/v1/finance/accounts/seed", headers=h_a).status_code == 200
    assert client.post("/api/v1/finance/accounts/seed", headers=h_b).status_code == 200

    # Create Company A records
    cust_a = client.post(
        "/api/v1/customers", headers=h_a,
        json={"name": "Secret Client A", "customer_type": "corporate"},
    ).json()
    sup_a = client.post(
        "/api/v1/suppliers", headers=h_a,
        json={"code": "SUP-A", "name": "Secret Supplier A"},
    ).json()
    proj_a = client.post(
        "/api/v1/projects", headers=h_a,
        json={"name": "Secret Project A", "activity": "contracting", "customer_id": cust_a["id"], "currency_code": "EGP"},
    ).json()
    inv_a = client.post(
        "/api/v1/finance/invoices", headers=h_a,
        json={
            "customer_id": cust_a["id"], "project_id": proj_a["id"],
            "invoice_date": str(date.today()), "due_date": str(date.today()),
            "currency_code": "EGP",
            "lines": [{"description": "Work", "quantity": "1", "unit_price": "2000.00"}],
        },
    ).json()
    bill_a = client.post(
        "/api/v1/finance/supplier-bills", headers=h_a,
        json={
            "supplier_id": sup_a["id"], "project_id": proj_a["id"],
            "bill_date": str(date.today()), "due_date": str(date.today()),
            "currency_code": "EGP",
            "lines": [{"description": "Cement", "quantity": "1", "unit_price": "500.00"}],
        },
    ).json()
    bdg_a = client.post(
        "/api/v1/finance/budgets", headers=h_a,
        json={"name_en": "Budget A", "budget_type": "annual", "currency_code": "EGP", "lines": [{"description": "Ops", "planned_amount": "10000.00"}]},
    ).json()
    bank_a = client.post(
        "/api/v1/finance/bank-accounts", headers=h_a,
        json={"code": "BNK-A", "bank_name": "NBE", "account_name": "Main A", "currency_code": "EGP", "opening_balance": "5000.00"},
    ).json()
    btx_charge = client.post(
        "/api/v1/finance/bank-transactions", headers=h_a,
        json={
            "bank_account_id": bank_a["id"], "tx_type": "charge",
            "tx_date": str(date.today()), "amount": "50.00",
            "currency_code": "EGP", "description": "Wire fee",
        },
    ).json()

    # Bank charge auto-journal posting & idempotency
    je_chg = client.post(f"/api/v1/finance/bank-transactions/{btx_charge['id']}/post", headers=h_a, json={})
    assert je_chg.status_code == 200, je_chg.text
    assert Decimal(je_chg.json()["total_debit"]) == Decimal("50.0000")
    je_chg_dup = client.post(f"/api/v1/finance/bank-transactions/{btx_charge['id']}/post", headers=h_a, json={})
    assert je_chg_dup.status_code == 200
    assert je_chg_dup.json()["id"] == je_chg.json()["id"]

    # Company B must NEVER read or mutate Company A's records
    assert client.get(f"/api/v1/customers/{cust_a['id']}", headers=h_b).status_code == 404
    assert client.get(f"/api/v1/projects/{proj_a['id']}", headers=h_b).status_code == 404
    assert client.get(f"/api/v1/finance/invoices/{inv_a['id']}", headers=h_b).status_code == 404
    assert client.post(f"/api/v1/finance/invoices/{inv_a['id']}/post", headers=h_b, json={}).status_code == 404
    assert client.get(f"/api/v1/finance/supplier-bills/{bill_a['id']}", headers=h_b).status_code == 404
    assert client.post(f"/api/v1/finance/supplier-bills/{bill_a['id']}/post", headers=h_b, json={}).status_code == 404
    assert client.get(f"/api/v1/finance/budgets/{bdg_a['id']}", headers=h_b).status_code == 404
    assert client.get(f"/api/v1/finance/journals/{je_chg.json()['id']}", headers=h_b).status_code == 404
    assert client.post(f"/api/v1/finance/bank-transactions/{btx_charge['id']}/post", headers=h_b, json={}).status_code == 404

    # Company B reports must be zero (no leakage from A)
    dash_b = client.get("/api/v1/finance/dashboard", headers=h_b).json()
    assert Decimal(dash_b["total_bank_balance"]) == Decimal("0.0000")
    assert Decimal(dash_b["total_invoiced_revenue"]) == Decimal("0.0000")
