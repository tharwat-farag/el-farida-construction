"""Milestone 2B — Procurement service extraction, PO/GRN detail & cancel, MR -> PO conversion tests."""

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient

from tests.test_material_requests import (
    _invite_and_accept,
    _register_and_create_company,
    _seed_project_and_materials,
)


def _seed_supplier_and_warehouse(
    client: TestClient, headers: dict[str, str], suffix: str
) -> dict[str, str]:
    s1 = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": f"SUP1-{suffix}", "name": "Supplier One"},
    )
    assert s1.status_code == 201, s1.text
    s2 = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"code": f"SUP2-{suffix}", "name": "Supplier Two"},
    )
    assert s2.status_code == 201, s2.text
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": f"WH-{suffix}", "name_en": "Main Warehouse"},
    )
    assert wh.status_code == 201, wh.text
    return {
        "supplier1_id": s1.json()["id"],
        "supplier2_id": s2.json()["id"],
        "warehouse_id": wh.json()["id"],
    }


def test_mr_split_conversion_idempotency_cancel_release_and_grn_endpoints(
    client: TestClient,
) -> None:
    owner_headers, company_id = _register_and_create_company(
        client, "m2b-owner@example.com", "Owner 2B", "M2BCO"
    )
    eng_headers = _invite_and_accept(
        client, owner_headers, company_id, "m2b-eng@example.com", "Eng 2B", "engineer"
    )
    # Use owner as approver / buyer, engineer as requester
    data = _seed_project_and_materials(client, owner_headers, "2B")
    proc = _seed_supplier_and_warehouse(client, owner_headers, "2B")
    today = date.today().isoformat()

    # 1. Engineer creates & submits MR for 100 bags
    mr = client.post(
        "/api/v1/procurement/material-requests",
        headers=eng_headers,
        json={
            "project_id": data["project_id"],
            "site_id": data["site_id"],
            "priority": "high",
            "lines": [{"material_id": data["m1_id"], "requested_qty": "100.0000"}],
        },
    )
    assert mr.status_code == 201, mr.text
    mr_id = mr.json()["id"]
    mr_line_id = mr.json()["lines"][0]["id"]

    # Draft MR cannot be converted
    bad_draft = client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/convert-to-po",
        headers=owner_headers,
        json={
            "supplier_id": proc["supplier1_id"],
            "order_date": today,
            "currency_code": "EGP",
            "lines": [
                {
                    "mr_line_id": mr_line_id,
                    "ordered_qty": "10.0000",
                    "unit_price": "150.0000",
                }
            ],
        },
    )
    assert bad_draft.status_code == 409

    # Submit and partially approve 80 of 100
    assert (
        client.post(
            f"/api/v1/procurement/material-requests/{mr_id}/submit",
            headers=eng_headers,
        ).status_code
        == 200
    )
    app = client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/approve",
        headers=owner_headers,
        json={"lines": [{"line_id": mr_line_id, "approved_qty": "80.0000"}]},
    )
    assert app.status_code == 200, app.text
    assert app.json()["status"] == "partially_approved"

    # 2. Split PO #1: 50 to Supplier 1 (with idempotency key)
    conv1_payload = {
        "supplier_id": proc["supplier1_id"],
        "order_date": today,
        "currency_code": "EGP",
        "idempotency_key": "conv-mr-po-1",
        "lines": [
            {
                "mr_line_id": mr_line_id,
                "ordered_qty": "50.0000",
                "unit_price": "120.0000",
            }
        ],
    }
    po1 = client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/convert-to-po",
        headers=owner_headers,
        json=conv1_payload,
    )
    assert po1.status_code == 201, po1.text
    assert po1.json()["material_request_id"] == mr_id
    assert po1.json()["lines"][0]["material_request_line_id"] == mr_line_id
    assert Decimal(po1.json()["total_amount"]) == Decimal("6000.0000")
    po1_id = po1.json()["id"]
    po1_line_id = po1.json()["lines"][0]["id"]

    # Idempotency replay returns same PO without increasing ordered_qty
    po1_dup = client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/convert-to-po",
        headers=owner_headers,
        json=conv1_payload,
    )
    assert po1_dup.status_code == 201
    assert po1_dup.json()["id"] == po1_id

    # 3. Over-order rejected (remaining = 30, asking for 31)
    over = client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/convert-to-po",
        headers=owner_headers,
        json={
            "supplier_id": proc["supplier2_id"],
            "order_date": today,
            "currency_code": "EGP",
            "lines": [
                {
                    "mr_line_id": mr_line_id,
                    "ordered_qty": "31.0000",
                    "unit_price": "125.0000",
                }
            ],
        },
    )
    assert over.status_code == 409

    # 4. Split PO #2: remaining 30 to Supplier 2
    po2 = client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/convert-to-po",
        headers=owner_headers,
        json={
            "supplier_id": proc["supplier2_id"],
            "order_date": today,
            "currency_code": "EGP",
            "lines": [
                {
                    "mr_line_id": mr_line_id,
                    "ordered_qty": "30.0000",
                    "unit_price": "115.0000",
                }
            ],
        },
    )
    assert po2.status_code == 201, po2.text
    po2_id = po2.json()["id"]

    # Verify MR line ordered_qty == 80.0000
    mr_check = client.get(
        f"/api/v1/procurement/material-requests/{mr_id}", headers=owner_headers
    )
    assert Decimal(mr_check.json()["lines"][0]["ordered_qty"]) == Decimal("80.0000")

    # 5. Cancel PO #2 releases 30 back to MR line
    cancelled = client.post(
        f"/api/v1/procurement/purchase-orders/{po2_id}/cancel",
        headers=owner_headers,
        json={"reason": "Supplier price revised"},
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"

    mr_after_cancel = client.get(
        f"/api/v1/procurement/material-requests/{mr_id}", headers=owner_headers
    )
    assert Decimal(mr_after_cancel.json()["lines"][0]["ordered_qty"]) == Decimal("50.0000")

    # PO detail endpoint works & supports filter by material_request_id
    po_detail = client.get(
        f"/api/v1/procurement/purchase-orders/{po1_id}", headers=owner_headers
    )
    assert po_detail.status_code == 200
    assert po_detail.json()["id"] == po1_id
    po_list = client.get(
        f"/api/v1/procurement/purchase-orders?material_request_id={mr_id}",
        headers=owner_headers,
    )
    assert len(po_list.json()) == 2

    # 6. Approve and receive PO #1, then confirm cancel is blocked
    assert (
        client.post(
            f"/api/v1/procurement/purchase-orders/{po1_id}/approve",
            headers=owner_headers,
        ).status_code
        == 200
    )
    grn = client.post(
        f"/api/v1/procurement/purchase-orders/{po1_id}/receive",
        headers=owner_headers,
        json={
            "warehouse_id": proc["warehouse_id"],
            "receipt_date": today,
            "lines": [{"po_line_id": po1_line_id, "received_qty": "20.0000"}],
        },
    )
    assert grn.status_code == 201, grn.text
    grn_id = grn.json()["id"]

    blocked_cancel = client.post(
        f"/api/v1/procurement/purchase-orders/{po1_id}/cancel",
        headers=owner_headers,
    )
    assert blocked_cancel.status_code == 409

    # 7. GRN list & detail endpoints
    grn_list = client.get(
        f"/api/v1/procurement/goods-receipts?po_id={po1_id}", headers=owner_headers
    )
    assert grn_list.status_code == 200
    assert len(grn_list.json()) == 1
    grn_detail = client.get(
        f"/api/v1/procurement/goods-receipts/{grn_id}", headers=owner_headers
    )
    assert grn_detail.status_code == 200
    assert len(grn_detail.json()["lines"]) == 1
    assert Decimal(grn_detail.json()["lines"][0]["received_qty"]) == Decimal("20.0000")

    # 8. Cross-company isolation
    other_headers, _ = _register_and_create_company(
        client, "m2b-other@example.com", "Other Co", "M2BOTH"
    )
    assert (
        client.get(
            f"/api/v1/procurement/purchase-orders/{po1_id}", headers=other_headers
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/procurement/goods-receipts/{grn_id}", headers=other_headers
        ).status_code
        == 404
    )
