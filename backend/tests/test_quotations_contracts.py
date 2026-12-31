from decimal import Decimal

from fastapi.testclient import TestClient


def _setup(client: TestClient, email: str, code: str, company_name: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": f"User {code}"},
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}
    comp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={"code": code, "name_en": company_name, "base_currency_code": "EGP"},
    )
    assert comp.status_code == 201, comp.text
    return headers


def test_quotations_revisions_pdf_contracts_amendments_and_schedule(client: TestClient) -> None:
    h_a = _setup(client, "qt_a@example.com", "QT-CO-A", "El Farida Alpha")
    h_b = _setup(client, "qt_b@example.com", "QT-CO-B", "Other Co Beta")

    cust = client.post("/api/v1/customers", headers=h_a, json={"name": "Acme Corp", "customer_type": "corporate"})
    assert cust.status_code == 201, cust.text
    cust_id = cust.json()["id"]

    proj = client.post("/api/v1/projects", headers=h_a, json={"name": "Mall X", "activity": "contracting", "customer_id": cust_id, "currency_code": "EGP"})
    assert proj.status_code == 201, proj.text
    proj_id = proj.json()["id"]

    # Create quotation with 10% header discount and 14% tax
    qt = client.post(
        "/api/v1/quotations",
        headers=h_a,
        json={
            "customer_id": cust_id,
            "project_id": proj_id,
            "title": "Mall X Civil Works",
            "currency_code": "EGP",
            "discount_type": "percent",
            "discount_value": "10",
            "tax_applicable": True,
            "tax_percent": "14",
        },
    )
    assert qt.status_code == 201, qt.text
    qt_id = qt.json()["id"]
    assert qt.json()["quotation_number"] == "QT-000001"

    # Cross-tenant isolation
    assert client.get(f"/api/v1/quotations/{qt_id}", headers=h_b).status_code == 404

    # Add line item: 100 * 1000 = 100,000
    qt = client.post(
        f"/api/v1/quotations/{qt_id}/items",
        headers=h_a,
        json={"description": "Concrete Slab", "unit_label": "m3", "quantity": "100", "unit_price": "1000"},
    )
    assert qt.status_code == 201, qt.text
    rev = qt.json()["current_revision"]
    # 100,000 - 10% (10,000) = 90,000; + 14% tax (12,600) = 102,600
    assert Decimal(rev["subtotal"]) == Decimal("100000.0000")
    assert Decimal(rev["discount_amount"]) == Decimal("10000.0000")
    assert Decimal(rev["tax_amount"]) == Decimal("12600.0000")
    assert Decimal(rev["total_amount"]) == Decimal("102600.0000")

    # Submit -> Approve -> Send -> Accept
    assert client.post(f"/api/v1/quotations/{qt_id}/submit", headers=h_a).status_code == 200
    assert client.post(f"/api/v1/quotations/{qt_id}/approve", headers=h_a).status_code == 200

    # Editing approved quotation blocked
    assert client.patch(f"/api/v1/quotations/{qt_id}", headers=h_a, json={"title": "Hack"}).status_code == 409

    # PDF export: both ar and en return valid PDF bytes
    ar_pdf = client.get(f"/api/v1/quotations/{qt_id}/pdf?lang=ar", headers=h_a)
    assert ar_pdf.status_code == 200
    assert ar_pdf.headers["content-type"] == "application/pdf"
    assert ar_pdf.content.startswith(b"%PDF-")
    pdf = client.get(f"/api/v1/quotations/{qt_id}/pdf?lang=en", headers=h_a)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-")

    # Share token returned once
    share = client.post(f"/api/v1/quotations/{qt_id}/share", headers=h_a, json={"expires_in_days": 7})
    assert share.status_code == 201
    assert len(share.json()["share_token"]) >= 20

    # Revise approved quotation -> creates Rev 2 (draft), preserves Rev 1
    rev2 = client.post(f"/api/v1/quotations/{qt_id}/revise", headers=h_a, json={"reason": "Client requested scope update"})
    assert rev2.status_code == 201
    assert rev2.json()["current_revision_number"] == 2
    revs = client.get(f"/api/v1/quotations/{qt_id}/revisions", headers=h_a).json()
    assert len(revs) == 2

    # Cannot create contract before accepted
    assert client.post("/api/v1/contracts/from-quotation", headers=h_a, json={"quotation_id": qt_id}).status_code == 409

    # Re-approve -> Send -> Accept -> Convert to Contract
    assert client.post(f"/api/v1/quotations/{qt_id}/submit", headers=h_a).status_code == 200
    assert client.post(f"/api/v1/quotations/{qt_id}/approve", headers=h_a).status_code == 200
    assert client.post(f"/api/v1/quotations/{qt_id}/send", headers=h_a).status_code == 200
    assert client.post(f"/api/v1/quotations/{qt_id}/accept", headers=h_a).status_code == 200

    cnt = client.post(
        "/api/v1/contracts/from-quotation",
        headers=h_a,
        json={"quotation_id": qt_id, "retention_percent": "5"},
    )
    assert cnt.status_code == 201, cnt.text
    cnt_id = cnt.json()["id"]
    assert cnt.json()["contract_number"] == "CNT-000001"
    assert Decimal(cnt.json()["contract_value"]) == Decimal("102600.0000")
    assert Decimal(cnt.json()["retention_amount"]) == Decimal("5130.0000")

    # Duplicate contract from same quotation blocked
    assert client.post("/api/v1/contracts/from-quotation", headers=h_a, json={"quotation_id": qt_id}).status_code == 409

    # Cross-tenant contract access blocked
    assert client.get(f"/api/v1/contracts/{cnt_id}", headers=h_b).status_code == 404

    # Approve -> Activate -> Amend
    assert client.post(f"/api/v1/contracts/{cnt_id}/approve", headers=h_a).status_code == 200
    assert client.post(f"/api/v1/contracts/{cnt_id}/activate", headers=h_a).status_code == 200

    amd = client.post(
        f"/api/v1/contracts/{cnt_id}/amendments",
        headers=h_a,
        json={"reason": "Additional parking area", "value_delta": "10000"},
    )
    assert amd.status_code == 201, amd.text
    assert Decimal(amd.json()["new_contract_value"]) == Decimal("112600.0000")

    # Payment schedule: 20% + 80% = 100% balanced
    client.post(
        f"/api/v1/contracts/{cnt_id}/payment-schedule",
        headers=h_a,
        json={"sequence_number": 1, "payment_type": "advance", "description": "Advance 20%", "percentage": "20"},
    )
    client.post(
        f"/api/v1/contracts/{cnt_id}/payment-schedule",
        headers=h_a,
        json={"sequence_number": 2, "payment_type": "final", "description": "Final 80%", "percentage": "80"},
    )
    sched = client.get(f"/api/v1/contracts/{cnt_id}/payment-schedule", headers=h_a).json()
    assert sched["is_balanced"] is True
    assert Decimal(sched["scheduled_total"]) == Decimal("112600.0000")
