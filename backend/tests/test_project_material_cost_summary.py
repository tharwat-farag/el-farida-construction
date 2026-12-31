"""Milestone 2C — Project Material Cost Summary end-to-end tests."""

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient

from tests.test_material_requests import (
    _invite_and_accept,
    _register_and_create_company,
    _seed_project_and_materials,
)
from tests.test_mr_po_conversion import _seed_supplier_and_warehouse


def test_project_material_cost_summary_end_to_end_with_reversal_and_isolation(
    client: TestClient,
) -> None:
    owner_headers, company_id = _register_and_create_company(
        client, "m2c-owner@example.com", "Owner 2C", "M2CCO"
    )
    eng_headers = _invite_and_accept(
        client, owner_headers, company_id, "m2c-eng@example.com", "Eng 2C", "engineer"
    )
    data = _seed_project_and_materials(client, owner_headers, "2C")
    proc = _seed_supplier_and_warehouse(client, owner_headers, "2C")
    today = date.today().isoformat()

    # 1. Engineer creates & submits MR for 100 bags of cement
    mr = client.post(
        "/api/v1/procurement/material-requests",
        headers=eng_headers,
        json={
            "project_id": data["project_id"],
            "site_id": data["site_id"],
            "lines": [{"material_id": data["m1_id"], "requested_qty": "100.0000"}],
        },
    )
    assert mr.status_code == 201, mr.text
    mr_id = mr.json()["id"]
    mr_line_id = mr.json()["lines"][0]["id"]
    assert (
        client.post(
            f"/api/v1/procurement/material-requests/{mr_id}/submit",
            headers=eng_headers,
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/api/v1/procurement/material-requests/{mr_id}/approve",
            headers=owner_headers,
            json={"lines": [{"line_id": mr_line_id, "approved_qty": "80.0000"}]},
        ).status_code
        == 200
    )

    # 2. Convert 60 to PO @ 150.0000 = 9000.0000 EGP, approve, receive 50 = 7500.0000
    po = client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/convert-to-po",
        headers=owner_headers,
        json={
            "supplier_id": proc["supplier1_id"],
            "order_date": today,
            "currency_code": "EGP",
            "lines": [
                {
                    "mr_line_id": mr_line_id,
                    "ordered_qty": "60.0000",
                    "unit_price": "150.0000",
                }
            ],
        },
    )
    assert po.status_code == 201, po.text
    po_id = po.json()["id"]
    po_line_id = po.json()["lines"][0]["id"]
    assert (
        client.post(
            f"/api/v1/procurement/purchase-orders/{po_id}/approve",
            headers=owner_headers,
        ).status_code
        == 200
    )
    grn = client.post(
        f"/api/v1/procurement/purchase-orders/{po_id}/receive",
        headers=owner_headers,
        json={
            "warehouse_id": proc["warehouse_id"],
            "receipt_date": today,
            "lines": [{"po_line_id": po_line_id, "received_qty": "50.0000"}],
        },
    )
    assert grn.status_code == 201, grn.text

    # 3. Issue 20 to project (3000.0000) and issue 10 (1500.0000) then reverse the 10
    iss1 = client.post(
        "/api/v1/inventory/issues",
        headers=owner_headers,
        json={
            "warehouse_id": proc["warehouse_id"],
            "material_id": data["m1_id"],
            "project_id": data["project_id"],
            "quantity": "20.0000",
            "idempotency_key": "m2c-iss-1",
        },
    )
    assert iss1.status_code == 201, iss1.text

    iss2 = client.post(
        "/api/v1/inventory/issues",
        headers=owner_headers,
        json={
            "warehouse_id": proc["warehouse_id"],
            "material_id": data["m1_id"],
            "project_id": data["project_id"],
            "quantity": "10.0000",
            "idempotency_key": "m2c-iss-2",
        },
    )
    assert iss2.status_code == 201, iss2.text
    iss2_id = iss2.json()["id"]

    rev = client.post(
        f"/api/v1/inventory/movements/{iss2_id}/reverse",
        headers=owner_headers,
        json={"reason": "Issued in error", "idempotency_key": "m2c-rev-2"},
    )
    assert rev.status_code == 201, rev.text

    # 4. Query project material cost summary
    summary = client.get(
        f"/api/v1/procurement/projects/{data['project_id']}/material-cost-summary",
        headers=owner_headers,
    )
    assert summary.status_code == 200, summary.text
    body = summary.json()
    assert body["mr_count"] == 1
    assert body["po_count"] == 1
    assert body["grn_count"] == 1
    assert body["issue_movement_count"] == 2
    assert body["reversal_movement_count"] == 1

    assert len(body["totals_by_currency"]) == 1
    egp = body["totals_by_currency"][0]
    assert egp["currency_code"] == "EGP"
    assert Decimal(egp["po_ordered_amount"]) == Decimal("9000.0000")
    assert Decimal(egp["po_received_amount"]) == Decimal("7500.0000")
    assert Decimal(egp["issued_cost"]) == Decimal("4500.0000")
    assert Decimal(egp["reversed_cost"]) == Decimal("1500.0000")
    assert Decimal(egp["net_consumed_cost"]) == Decimal("3000.0000")

    assert len(body["materials"]) == 1
    mat = body["materials"][0]
    assert Decimal(mat["mr_requested_qty"]) == Decimal("100.0000")
    assert Decimal(mat["mr_approved_qty"]) == Decimal("80.0000")
    assert Decimal(mat["mr_ordered_qty"]) == Decimal("60.0000")
    assert Decimal(mat["po_ordered_qty"]) == Decimal("60.0000")
    assert Decimal(mat["po_received_qty"]) == Decimal("50.0000")
    assert Decimal(mat["issued_qty"]) == Decimal("30.0000")
    assert Decimal(mat["reversed_qty"]) == Decimal("10.0000")
    assert Decimal(mat["net_consumed_qty"]) == Decimal("20.0000")
    assert Decimal(mat["net_consumed_cost"]) == Decimal("3000.0000")

    # 5. Cross-company isolation
    other_headers, _ = _register_and_create_company(
        client, "m2c-other@example.com", "Other 2C", "M2COTH"
    )
    assert (
        client.get(
            f"/api/v1/procurement/projects/{data['project_id']}/material-cost-summary",
            headers=other_headers,
        ).status_code
        == 404
    )
