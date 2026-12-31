from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.real_estate import DevelopmentProject


def _setup(client: TestClient, email: str, code: str, name: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": f"User {code}"},
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}
    comp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={"code": code, "name_en": name, "base_currency_code": "EGP"},
    )
    assert comp.status_code == 201, comp.text
    return headers


def test_real_estate_units_pricing_reservations_sales_installments_handover(
    client: TestClient, db_session: Session
) -> None:
    h_a = _setup(client, "re_a@example.com", "RE-CO-A", "El Farida Dev A")
    h_b = _setup(client, "re_b@example.com", "RE-CO-B", "Other Dev B")

    cust = client.post(
        "/api/v1/customers",
        headers=h_a,
        json={"name": "Sara Mansour", "customer_type": "individual"},
    ).json()

    # Create a development project (which auto-creates development_projects record via projects service)
    proj = client.post(
        "/api/v1/projects",
        headers=h_a,
        json={
            "name": "El Farida Residence",
            "activity": "development",
            "currency_code": "EGP",
            "development_details": {"development_type": "residential"},
        },
    )
    assert proj.status_code == 201, proj.text
    proj_id = proj.json()["id"]
    import uuid
    dp = db_session.scalar(
        select(DevelopmentProject).where(DevelopmentProject.project_id == uuid.UUID(proj_id))
    )
    assert dp is not None
    dev_proj_id = str(dp.id)

    # 1. Unit type, unit creation & price history
    ut = client.post(
        "/api/v1/unit-types",
        headers=h_a,
        json={"code": "APT", "name_en": "Apartment", "name_ar": "شقة"},
    )
    assert ut.status_code == 201, ut.text

    unit = client.post(
        "/api/v1/units",
        headers=h_a,
        json={
            "development_project_id": dev_proj_id,
            "unit_code": "B1-101",
            "unit_type_id": ut.json()["id"],
            "area_sqm": "150",
            "currency_code": "EGP",
            "list_price": "3000000",
        },
    )
    assert unit.status_code == 201, unit.text
    unit_id = unit.json()["id"]
    assert Decimal(unit.json()["price_per_sqm"]) == Decimal("20000.0000")

    # Cross-tenant isolation
    assert client.get(f"/api/v1/units/{unit_id}/price-history", headers=h_b).json() == []

    # Update price -> preserves history
    upd = client.post(
        f"/api/v1/units/{unit_id}/price",
        headers=h_a,
        json={"new_price": "3300000", "reason": "Phase 2 launch adjustment"},
    )
    assert upd.status_code == 200, upd.text
    hist = client.get(f"/api/v1/units/{unit_id}/price-history", headers=h_a).json()
    assert len(hist) == 2

    # Features
    feat = client.post(
        f"/api/v1/units/{unit_id}/features",
        headers=h_a,
        json={"category": "Parking", "name_en": "Underground Garage", "name_ar": "جراج"},
    )
    assert feat.status_code == 201, feat.text

    # 2. Reservation + duplicate active reservation blocked + cancel releases unit
    res1 = client.post(
        "/api/v1/reservations",
        headers=h_a,
        json={
            "unit_id": unit_id,
            "customer_id": cust["id"],
            "reservation_amount": "100000",
            "currency_code": "EGP",
        },
    )
    assert res1.status_code == 201, res1.text
    res_dup = client.post(
        "/api/v1/reservations",
        headers=h_a,
        json={
            "unit_id": unit_id,
            "customer_id": cust["id"],
            "reservation_amount": "50000",
            "currency_code": "EGP",
        },
    )
    assert res_dup.status_code == 409

    # Cancel releases unit back to available
    assert (
        client.post(f"/api/v1/reservations/{res1.json()['id']}/cancel", headers=h_a).status_code
        == 200
    )
    avail = client.get("/api/v1/real-estate/availability", headers=h_a).json()
    assert avail["available_units"] == 1

    # Re-reserve then convert to sale
    res2 = client.post(
        "/api/v1/reservations",
        headers=h_a,
        json={
            "unit_id": unit_id,
            "customer_id": cust["id"],
            "reservation_amount": "100000",
            "currency_code": "EGP",
        },
    ).json()

    sale = client.post(
        "/api/v1/property-sales",
        headers=h_a,
        json={
            "unit_id": unit_id,
            "customer_id": cust["id"],
            "currency_code": "EGP",
            "amount": "3300000",
            "down_payment_amount": "300000",
            "reservation_id": res2["id"],
        },
    )
    assert sale.status_code == 201, sale.text
    sale_id = sale.json()["id"]
    assert sale.json()["contract_number"] == "SALE-000001"

    # Duplicate sale on same unit blocked
    assert (
        client.post(
            "/api/v1/property-sales",
            headers=h_a,
            json={
                "unit_id": unit_id,
                "customer_id": cust["id"],
                "currency_code": "EGP",
                "amount": "3300000",
            },
        ).status_code
        == 409
    )

    # 3. Installment plan reconciles exact remaining balance (3,000,000 / 3 = 1,000,000 each)
    plan = client.post(
        "/api/v1/installment-plans",
        headers=h_a,
        json={
            "sale_id": sale_id,
            "installments_count": 3,
            "first_due_date": str(date.today()),
            "frequency_months": 3,
        },
    )
    assert plan.status_code == 201, plan.text
    assert Decimal(plan.json()["total_scheduled_amount"]) == Decimal("3000000.0000")
    assert len(plan.json()["installments"]) == 3

    # 4. Handover + open defect blocks completion
    ho = client.post(
        "/api/v1/handovers",
        headers=h_a,
        json={
            "unit_id": unit_id,
            "customer_id": cust["id"],
            "sale_id": sale_id,
            "planned_handover_date": str(date.today()),
        },
    )
    assert ho.status_code == 201, ho.text
    ho_id = ho.json()["id"]
    assert ho.json()["handover_number"] == "HO-000001"

    defect = client.post(
        f"/api/v1/handovers/{ho_id}/defects",
        headers=h_a,
        json={"description": "Window seal adjustment", "severity": "medium"},
    )
    assert defect.status_code == 201, defect.text
    assert (
        client.post(f"/api/v1/handovers/{ho_id}/complete", headers=h_a).status_code
        == 409
    )
