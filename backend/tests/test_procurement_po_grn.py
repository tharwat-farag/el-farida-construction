from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient


def _setup(client: TestClient, email: str, code: str) -> dict[str, str]:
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


def test_procurement_po_grn_partial_full_and_over_receive_guard(client: TestClient) -> None:
    h_a = _setup(client, "proc_a@example.com", "PROCA")
    h_b = _setup(client, "proc_b@example.com", "PROCB")

    uom = client.post("/api/v1/units-of-measure", headers=h_a, json={"code": "TON", "name_en": "Ton"})
    assert uom.status_code == 201, uom.text
    sup = client.post("/api/v1/suppliers", headers=h_a, json={"code": "SUP-PO1", "name": "Cement Corp"})
    assert sup.status_code == 201, sup.text
    mat = client.post(
        "/api/v1/materials",
        headers=h_a,
        json={"code": "MAT-PO1", "name_en": "Portland Cement", "unit_id": uom.json()["id"]},
    )
    assert mat.status_code == 201, mat.text
    wh = client.post("/api/v1/warehouses", headers=h_a, json={"code": "WH-PO1", "name_en": "Main Store"})
    assert wh.status_code == 201, wh.text

    # Create PO for 10 tons @ 100
    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=h_a,
        json={
            "supplier_id": sup.json()["id"],
            "order_date": str(date.today()),
            "currency_code": "EGP",
            "lines": [{"material_id": mat.json()["id"], "ordered_qty": "10.0000", "unit_price": "100.0000"}],
        },
    )
    assert po.status_code == 201, po.text
    po_id = po.json()["id"]
    line_id = po.json()["lines"][0]["id"]
    assert Decimal(po.json()["total_amount"]) == Decimal("1000.0000")

    # Approve PO
    appr = client.post(f"/api/v1/procurement/purchase-orders/{po_id}/approve", headers=h_a)
    assert appr.status_code == 200, appr.text
    assert appr.json()["status"] == "approved"

    # Partial receipt: 4 tons
    grn1 = client.post(
        f"/api/v1/procurement/purchase-orders/{po_id}/receive",
        headers=h_a,
        json={
            "warehouse_id": wh.json()["id"],
            "receipt_date": str(date.today()),
            "idempotency_key": "grn-test-1",
            "lines": [{"po_line_id": line_id, "received_qty": "4.0000"}],
        },
    )
    assert grn1.status_code == 201, grn1.text

    # Idempotent replay returns same GRN
    grn1_dup = client.post(
        f"/api/v1/procurement/purchase-orders/{po_id}/receive",
        headers=h_a,
        json={
            "warehouse_id": wh.json()["id"],
            "receipt_date": str(date.today()),
            "idempotency_key": "grn-test-1",
            "lines": [{"po_line_id": line_id, "received_qty": "4.0000"}],
        },
    )
    assert grn1_dup.status_code == 201
    assert grn1_dup.json()["id"] == grn1.json()["id"]

    # Over-receive rejected (7 > remaining 6)
    over = client.post(
        f"/api/v1/procurement/purchase-orders/{po_id}/receive",
        headers=h_a,
        json={
            "warehouse_id": wh.json()["id"],
            "receipt_date": str(date.today()),
            "lines": [{"po_line_id": line_id, "received_qty": "7.0000"}],
        },
    )
    assert over.status_code == 409

    # Final receipt: 6 tons -> PO becomes 'received'
    grn2 = client.post(
        f"/api/v1/procurement/purchase-orders/{po_id}/receive",
        headers=h_a,
        json={
            "warehouse_id": wh.json()["id"],
            "receipt_date": str(date.today()),
            "lines": [{"po_line_id": line_id, "received_qty": "6.0000"}],
        },
    )
    assert grn2.status_code == 201, grn2.text

    pos_a = client.get("/api/v1/procurement/purchase-orders", headers=h_a).json()
    assert pos_a[0]["status"] == "received"
    assert Decimal(pos_a[0]["lines"][0]["received_qty"]) == Decimal("10.0000")

    # Tenant isolation
    assert client.get("/api/v1/procurement/purchase-orders", headers=h_b).json() == []
