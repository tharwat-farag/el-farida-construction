from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient


def _auth_company(client: TestClient, email: str, name: str, code: str, company_name: str) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": name},
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}
    comp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={"code": code, "name_en": company_name, "base_currency_code": "EGP"},
    )
    assert comp.status_code == 201, comp.text
    return headers, comp.json()["id"]


def test_materials_suppliers_pricing_inventory_and_boq_snapshot(client: TestClient) -> None:
    h_a, _ = _auth_company(client, "mat_a@example.com", "Owner A", "MAT-CO-A", "Alpha Materials")
    h_b, _ = _auth_company(client, "mat_b@example.com", "Owner B", "MAT-CO-B", "Beta Builders")

    # 1. UOM & Materials CRUD
    uom = client.post(
        "/api/v1/units-of-measure",
        headers=h_a,
        json={"code": "bag", "name_en": "Bag", "name_ar": "شيكارة"},
    )
    assert uom.status_code == 201, uom.text
    uom_id = uom.json()["id"]

    m1 = client.post(
        "/api/v1/materials",
        headers=h_a,
        json={
            "name_en": "Portland Cement",
            "name_ar": "أسمنت بورتلاندي",
            "unit_id": uom_id,
            "default_wastage_percent": "5",
            "low_stock_threshold": "50",
        },
    )
    assert m1.status_code == 201, m1.text
    mat_id = m1.json()["id"]
    assert m1.json()["code"] == "MAT-000001"

    m2 = client.post(
        "/api/v1/materials",
        headers=h_a,
        json={"name_en": "Pozzolanic Cement", "unit_id": uom_id},
    )
    assert m2.status_code == 201, m2.text

    # Cross-tenant isolation
    assert client.get(f"/api/v1/materials/{mat_id}", headers=h_b).status_code == 404

    # Material alternative
    alt = client.post(
        f"/api/v1/materials/{mat_id}/alternatives",
        headers=h_a,
        json={"alternative_material_id": m2.json()["id"], "relation_type": "alternative"},
    )
    assert alt.status_code == 201, alt.text

    # 2. Supplier CRUD, evaluation, material link
    sup = client.post(
        "/api/v1/suppliers",
        headers=h_a,
        json={"name": "Nile Cement Co.", "phone": "01000000000", "payment_terms": "Net 30"},
    )
    assert sup.status_code == 201, sup.text
    sup_id = sup.json()["id"]
    assert client.get(f"/api/v1/suppliers/{sup_id}", headers=h_b).status_code == 404

    ev = client.post(
        f"/api/v1/suppliers/{sup_id}/evaluations",
        headers=h_a,
        json={"quality_score": 5, "delivery_score": 4, "price_score": 3},
    )
    assert ev.status_code == 201, ev.text
    assert Decimal(ev.json()["overall_score"]) == Decimal("4.0000")

    # 3. Supplier pricing + overlapping date range rejection
    now = datetime.now(timezone.utc)
    p1 = client.post(
        "/api/v1/supplier-prices",
        headers=h_a,
        json={
            "material_id": mat_id,
            "supplier_id": sup_id,
            "currency_code": "EGP",
            "unit_price": "180.00",
            "effective_from": now.isoformat(),
            "effective_to": (now + timedelta(days=30)).isoformat(),
            "source": "Quote #101",
        },
    )
    assert p1.status_code == 201, p1.text
    price_id = p1.json()["id"]

    # Overlapping range rejected with 409
    p_dup = client.post(
        "/api/v1/supplier-prices",
        headers=h_a,
        json={
            "material_id": mat_id,
            "supplier_id": sup_id,
            "currency_code": "EGP",
            "unit_price": "190.00",
            "effective_from": (now + timedelta(days=10)).isoformat(),
        },
    )
    assert p_dup.status_code == 409

    # Future non-overlapping price succeeds
    p2 = client.post(
        "/api/v1/supplier-prices",
        headers=h_a,
        json={
            "material_id": mat_id,
            "supplier_id": sup_id,
            "currency_code": "EGP",
            "unit_price": "220.00",
            "effective_from": (now + timedelta(days=31)).isoformat(),
        },
    )
    assert p2.status_code == 201, p2.text

    # 4. Warehouses & Inventory (WAC, negative stock guard, idempotency, transfer, reversal)
    w1 = client.post("/api/v1/warehouses", headers=h_a, json={"code": "WH-MAIN", "name_en": "Main Store"})
    w2 = client.post("/api/v1/warehouses", headers=h_a, json={"code": "WH-SITE", "name_en": "Site Store"})
    assert w1.status_code == 201 and w2.status_code == 201
    w1_id, w2_id = w1.json()["id"], w2.json()["id"]

    # Receipt 100 @ 100
    r1 = client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": w1_id,
            "material_id": mat_id,
            "supplier_id": sup_id,
            "quantity": "100",
            "unit_cost": "100",
            "currency_code": "EGP",
            "idempotency_key": "rec-1",
        },
    )
    assert r1.status_code == 201, r1.text

    # Duplicate idempotency key rejected
    r_dup = client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": w1_id,
            "material_id": mat_id,
            "quantity": "100",
            "unit_cost": "100",
            "currency_code": "EGP",
            "idempotency_key": "rec-1",
        },
    )
    assert r_dup.status_code == 409

    # Receipt 100 @ 200 -> WAC = 150
    r2 = client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": w1_id,
            "material_id": mat_id,
            "quantity": "100",
            "unit_cost": "200",
            "currency_code": "EGP",
            "idempotency_key": "rec-2",
        },
    )
    assert r2.status_code == 201, r2.text

    # Cannot archive material with positive inventory
    assert client.post(f"/api/v1/materials/{mat_id}/archive", headers=h_a).status_code == 409

    # Issue 250 rejected (negative stock prevented)
    bad_issue = client.post(
        "/api/v1/inventory/issues",
        headers=h_a,
        json={
            "warehouse_id": w1_id,
            "material_id": mat_id,
            "quantity": "250",
            "idempotency_key": "iss-bad",
        },
    )
    assert bad_issue.status_code == 409

    # Transfer 50 from WH-MAIN to WH-SITE
    tr = client.post(
        "/api/v1/inventory/transfers",
        headers=h_a,
        json={
            "from_warehouse_id": w1_id,
            "to_warehouse_id": w2_id,
            "material_id": mat_id,
            "quantity": "50",
            "idempotency_key": "tr-1",
        },
    )
    assert tr.status_code == 201, tr.text
    assert len(tr.json()) == 2

    # Verify WAC = 150 in both warehouses
    bals = client.get(f"/api/v1/inventory/balances?material_id={mat_id}", headers=h_a).json()
    bal_map = {b["warehouse_id"]: b for b in bals}
    assert Decimal(bal_map[w1_id]["quantity"]) == Decimal("150.0000")
    assert Decimal(bal_map[w1_id]["avg_unit_cost"]) == Decimal("150.0000")
    assert Decimal(bal_map[w2_id]["quantity"]) == Decimal("50.0000")
    assert Decimal(bal_map[w2_id]["avg_unit_cost"]) == Decimal("150.0000")

    # Issue 10 from WH-MAIN then reverse it
    iss = client.post(
        "/api/v1/inventory/issues",
        headers=h_a,
        json={"warehouse_id": w1_id, "material_id": mat_id, "quantity": "10", "idempotency_key": "iss-1"},
    )
    assert iss.status_code == 201, iss.text
    rev = client.post(
        f"/api/v1/inventory/movements/{iss.json()['id']}/reverse",
        headers=h_a,
        json={"reason": "Issued by mistake", "idempotency_key": "rev-1"},
    )
    assert rev.status_code == 201, rev.text
    # Double reversal blocked
    assert (
        client.post(
            f"/api/v1/inventory/movements/{iss.json()['id']}/reverse",
            headers=h_a,
            json={"reason": "Again", "idempotency_key": "rev-2"},
        ).status_code
        == 409
    )

    # 5. BOQ Integration: select supplier price snapshot + approved immutability
    proj = client.post(
        "/api/v1/projects",
        headers=h_a,
        json={"name": "Site X", "activity": "contracting", "currency_code": "EGP"},
    ).json()
    est = client.post(
        "/api/v1/estimates",
        headers=h_a,
        json={"project_id": proj["id"], "title": "BOQ 1", "currency_code": "EGP"},
    ).json()
    sec = client.post(
        f"/api/v1/estimates/{est['id']}/sections",
        headers=h_a,
        json={"section_code": "S1", "section_name": "Concrete"},
    ).json()
    item = client.post(
        f"/api/v1/boq-sections/{sec['id']}/items",
        headers=h_a,
        json={"item_code": "I1", "description": "Slab", "unit_code": "m3", "quantity": "10", "unit_cost": "0"},
    ).json()
    comp = client.post(
        f"/api/v1/boq-items/{item['id']}/components",
        headers=h_a,
        json={"component_type": "material", "description": "Cement", "quantity": "1", "unit_rate": "0"},
    ).json()

    sel = client.post(
        f"/api/v1/boq-components/{comp['id']}/select-supplier-price",
        headers=h_a,
        json={"supplier_price_id": price_id},
    )
    assert sel.status_code == 200, sel.text
    assert Decimal(sel.json()["unit_rate"]) == Decimal("180.0000")

    # Approve estimate -> cannot change component supplier price anymore
    appr = client.post(f"/api/v1/estimates/{est['id']}/approve", headers=h_a)
    assert appr.status_code == 200
    blocked = client.post(
        f"/api/v1/boq-components/{comp['id']}/select-supplier-price",
        headers=h_a,
        json={"supplier_price_id": p2.json()["id"]},
    )
    assert blocked.status_code == 409
