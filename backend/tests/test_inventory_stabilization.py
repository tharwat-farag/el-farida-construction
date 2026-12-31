"""Phase 1: Inventory Engine Stabilization tests.

Covers:
1. Normal receipt and Weighted Average Cost (WAC) calculation.
2. Normal issue using company's configured base currency (non-EGP).
3. Receipt reversal with no subsequent movements (exact WAC restoration).
4. Receipt reversal after subsequent movements (safely rejected with 409).
5. Insufficient stock during receipt reversal (safely rejected with 409).
6. Goods receipt reference persistence via procurement PO -> GRN flow.
7. Multi-company tenant isolation for movements and reversals.
"""

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient


def _auth_company(
    client: TestClient,
    email: str,
    name: str,
    code: str,
    company_name: str,
    base_currency_code: str = "EGP",
) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": name},
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}
    comp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "code": code,
            "name_en": company_name,
            "base_currency_code": base_currency_code,
        },
    )
    assert comp.status_code == 201, comp.text
    return headers, comp.json()["id"]


def _seed_basic_entities(client: TestClient, headers: dict[str, str], suffix: str) -> dict[str, str]:
    uom = client.post(
        "/api/v1/units-of-measure",
        headers=headers,
        json={"code": f"TON-{suffix}", "name_en": "Metric Ton"},
    )
    assert uom.status_code == 201, uom.text
    mat = client.post(
        "/api/v1/materials",
        headers=headers,
        json={"name_en": f"Steel Rebar {suffix}", "unit_id": uom.json()["id"]},
    )
    assert mat.status_code == 201, mat.text
    wh = client.post(
        "/api/v1/warehouses",
        headers=headers,
        json={"code": f"WH-{suffix}", "name_en": f"Warehouse {suffix}"},
    )
    assert wh.status_code == 201, wh.text
    sup = client.post(
        "/api/v1/suppliers",
        headers=headers,
        json={"name": f"Supplier {suffix}"},
    )
    assert sup.status_code == 201, sup.text
    return {
        "uom_id": uom.json()["id"],
        "material_id": mat.json()["id"],
        "warehouse_id": wh.json()["id"],
        "supplier_id": sup.json()["id"],
    }


def _get_balance(client: TestClient, headers: dict[str, str], wh_id: str, mat_id: str) -> dict:
    resp = client.get(
        f"/api/v1/inventory/balances?warehouse_id={wh_id}&material_id={mat_id}",
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    rows = resp.json()
    assert len(rows) == 1, f"Expected 1 balance row, got {rows}"
    return rows[0]


def test_wac_receipt_reversal_without_subsequent_movements(client: TestClient) -> None:
    h_a, _ = _auth_company(client, "inv_wac_a@example.com", "Owner A", "INV-WAC-A", "Alpha Co")
    ids = _seed_basic_entities(client, h_a, "A1")

    # Receipt 1: 100 @ 10.00 -> qty=100, WAC=10.00
    r1 = client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "100",
            "unit_cost": "10.00",
            "currency_code": "EGP",
            "idempotency_key": "wac-r1",
        },
    )
    assert r1.status_code == 201, r1.text
    bal1 = _get_balance(client, h_a, ids["warehouse_id"], ids["material_id"])
    assert Decimal(bal1["quantity"]) == Decimal("100.0000")
    assert Decimal(bal1["avg_unit_cost"]) == Decimal("10.0000")

    # Receipt 2: 50 @ 16.00 -> qty=150, WAC=(1000+800)/150=12.00
    r2 = client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "50",
            "unit_cost": "16.00",
            "currency_code": "EGP",
            "idempotency_key": "wac-r2",
        },
    )
    assert r2.status_code == 201, r2.text
    bal2 = _get_balance(client, h_a, ids["warehouse_id"], ids["material_id"])
    assert Decimal(bal2["quantity"]) == Decimal("150.0000")
    assert Decimal(bal2["avg_unit_cost"]) == Decimal("12.0000")

    # Reverse Receipt 2 (no subsequent movements) -> qty=100, WAC restored to 10.00
    rev = client.post(
        f"/api/v1/inventory/movements/{r2.json()['id']}/reverse",
        headers=h_a,
        json={"reason": "Entered wrong delivery batch", "idempotency_key": "wac-rev-r2"},
    )
    assert rev.status_code == 201, rev.text
    bal3 = _get_balance(client, h_a, ids["warehouse_id"], ids["material_id"])
    assert Decimal(bal3["quantity"]) == Decimal("100.0000")
    assert Decimal(bal3["avg_unit_cost"]) == Decimal("10.0000")


def test_receipt_reversal_blocked_after_subsequent_movement_and_insufficient_stock(client: TestClient) -> None:
    h_a, _ = _auth_company(client, "inv_sub_a@example.com", "Owner A", "INV-SUB-A", "Sub Co")
    ids = _seed_basic_entities(client, h_a, "S1")

    r1 = client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "10",
            "unit_cost": "100.00",
            "currency_code": "EGP",
            "idempotency_key": "sub-r1",
        },
    )
    assert r1.status_code == 201, r1.text

    # Subsequent receipt
    r2 = client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "10",
            "unit_cost": "200.00",
            "currency_code": "EGP",
            "idempotency_key": "sub-r2",
        },
    )
    assert r2.status_code == 201, r2.text

    # Attempting to reverse r1 after r2 must fail with 409 (unsafe WAC reversal)
    rev1 = client.post(
        f"/api/v1/inventory/movements/{r1.json()['id']}/reverse",
        headers=h_a,
        json={"reason": "Late reversal attempt", "idempotency_key": "sub-rev-r1"},
    )
    assert rev1.status_code == 409, rev1.text
    assert "subsequent stock movements" in rev1.json()["error"]["message"].lower()

    # Balance must remain untouched (qty=20, WAC=150.00)
    bal = _get_balance(client, h_a, ids["warehouse_id"], ids["material_id"])
    assert Decimal(bal["quantity"]) == Decimal("20.0000")
    assert Decimal(bal["avg_unit_cost"]) == Decimal("150.0000")

    # Issue 15 so only 5 remains, then try reversing r2 (qty=10) -> insufficient stock 409
    iss = client.post(
        "/api/v1/inventory/issues",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "15",
            "idempotency_key": "sub-iss-1",
        },
    )
    assert iss.status_code == 201, iss.text
    rev2 = client.post(
        f"/api/v1/inventory/movements/{r2.json()['id']}/reverse",
        headers=h_a,
        json={"reason": "Try over-reverse", "idempotency_key": "sub-rev-r2"},
    )
    assert rev2.status_code == 409, rev2.text
    assert "insufficient stock" in rev2.json()["error"]["message"].lower()


def test_non_egp_company_currency_handling_and_mismatch_guard(client: TestClient) -> None:
    h_usd, _ = _auth_company(
        client,
        "inv_usd@example.com",
        "USD Owner",
        "INV-USD-1",
        "Gulf Builders USD",
        base_currency_code="USD",
    )
    ids = _seed_basic_entities(client, h_usd, "U1")

    # Issue on empty balance (before any receipt) should NOT default to EGP — it hits
    # insufficient stock, and receiving USD should create a USD balance.
    r_usd = client.post(
        "/api/v1/inventory/receipts",
        headers=h_usd,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "20",
            "unit_cost": "50.00",
            "currency_code": "USD",
            "idempotency_key": "usd-r1",
        },
    )
    assert r_usd.status_code == 201, r_usd.text
    assert r_usd.json()["currency_code"] == "USD"

    # Attempting to receive EGP into a USD balance must fail with 409 (no silent mixing)
    r_mix = client.post(
        "/api/v1/inventory/receipts",
        headers=h_usd,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "5",
            "unit_cost": "100.00",
            "currency_code": "EGP",
            "idempotency_key": "usd-r-mix",
        },
    )
    assert r_mix.status_code == 409, r_mix.text

    # Issue uses USD balance currency
    iss = client.post(
        "/api/v1/inventory/issues",
        headers=h_usd,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "4",
            "idempotency_key": "usd-iss-1",
        },
    )
    assert iss.status_code == 201, iss.text
    assert iss.json()["currency_code"] == "USD"
    assert Decimal(iss.json()["total_cost"]) == Decimal("200.0000")

    # Adjustment in without explicit currency_code uses company base currency (USD)
    adj = client.post(
        "/api/v1/inventory/adjustments",
        headers=h_usd,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "direction": "in",
            "quantity": "2",
            "unit_cost": "55.00",
            "reason": "Cycle count gain",
            "idempotency_key": "usd-adj-1",
        },
    )
    assert adj.status_code == 201, adj.text
    assert adj.json()["currency_code"] == "USD"


def test_goods_receipt_reference_persistence_and_tenant_isolation(client: TestClient) -> None:
    h_a, _ = _auth_company(client, "inv_grn_a@example.com", "Owner A", "INV-GRN-A", "GRN Co A")
    h_b, _ = _auth_company(client, "inv_grn_b@example.com", "Owner B", "INV-GRN-B", "GRN Co B")
    ids = _seed_basic_entities(client, h_a, "G1")

    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=h_a,
        json={
            "supplier_id": ids["supplier_id"],
            "order_date": str(date.today()),
            "currency_code": "EGP",
            "lines": [{"material_id": ids["material_id"], "ordered_qty": "10", "unit_price": "120.00"}],
        },
    )
    assert po.status_code == 201, po.text
    po_id = po.json()["id"]
    line_id = po.json()["lines"][0]["id"]

    appr = client.post(f"/api/v1/procurement/purchase-orders/{po_id}/approve", headers=h_a)
    assert appr.status_code == 200, appr.text

    grn = client.post(
        f"/api/v1/procurement/purchase-orders/{po_id}/receive",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "receipt_date": str(date.today()),
            "idempotency_key": "grn-ref-1",
            "lines": [{"po_line_id": line_id, "received_qty": "6"}],
        },
    )
    assert grn.status_code == 201, grn.text
    grn_number = grn.json()["grn_number"]

    # StockMovement must persist GRN reference_number
    mvs = client.get("/api/v1/inventory/movements", headers=h_a)
    assert mvs.status_code == 200, mvs.text
    assert len(mvs.json()) == 1
    mv = mvs.json()[0]
    assert mv["reference_number"] == grn_number
    assert Decimal(mv["quantity"]) == Decimal("6.0000")

    # Direct receipt with only reference_type + reference_id also persists traceability
    direct = client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "2",
            "unit_cost": "125.00",
            "currency_code": "EGP",
            "reference_type": "goods_receipt",
            "reference_id": grn.json()["id"],
            "idempotency_key": "grn-ref-direct",
        },
    )
    assert direct.status_code == 201, direct.text
    assert direct.json()["reference_number"] == f"goods_receipt:{grn.json()['id']}"

    # Multi-company isolation: Company B cannot see or reverse Company A's movement
    mvs_b = client.get("/api/v1/inventory/movements", headers=h_b)
    assert mvs_b.status_code == 200
    assert mvs_b.json() == []
    rev_b = client.post(
        f"/api/v1/inventory/movements/{mv['id']}/reverse",
        headers=h_b,
        json={"reason": "Cross-tenant attempt", "idempotency_key": "cross-tenant-rev"},
    )
    assert rev_b.status_code == 404, rev_b.text


def test_multiline_grn_rolls_back_atomically_on_later_line_failure(client: TestClient) -> None:
    h_a, _ = _auth_company(client, "inv_atom@example.com", "Owner A", "INV-ATOM", "Atomic GRN Co")
    ids1 = _seed_basic_entities(client, h_a, "AT1")
    mat2 = client.post(
        "/api/v1/materials",
        headers=h_a,
        json={"name_en": "Cement AT2", "unit_id": ids1["uom_id"]},
    )
    assert mat2.status_code == 201, mat2.text
    mat2_id = mat2.json()["id"]

    po = client.post(
        "/api/v1/procurement/purchase-orders",
        headers=h_a,
        json={
            "supplier_id": ids1["supplier_id"],
            "order_date": str(date.today()),
            "currency_code": "EGP",
            "lines": [
                {"material_id": ids1["material_id"], "ordered_qty": "10", "unit_price": "100.00"},
                {"material_id": mat2_id, "ordered_qty": "5", "unit_price": "200.00"},
            ],
        },
    )
    assert po.status_code == 201, po.text
    po_id = po.json()["id"]
    l1_id, l2_id = po.json()["lines"][0]["id"], po.json()["lines"][1]["id"]
    assert client.post(f"/api/v1/procurement/purchase-orders/{po_id}/approve", headers=h_a).status_code == 200

    # Line 1 valid (4 <= 10), line 2 over-receive (9 > 5) -> ENTIRE GRN must roll back
    fail = client.post(
        f"/api/v1/procurement/purchase-orders/{po_id}/receive",
        headers=h_a,
        json={
            "warehouse_id": ids1["warehouse_id"],
            "receipt_date": str(date.today()),
            "idempotency_key": "grn-atomic-fail",
            "lines": [
                {"po_line_id": l1_id, "received_qty": "4"},
                {"po_line_id": l2_id, "received_qty": "9"},
            ],
        },
    )
    assert fail.status_code == 409, fail.text

    # Verify zero movements, zero balances, and PO still approved with 0 received_qty
    assert client.get("/api/v1/inventory/movements", headers=h_a).json() == []
    assert client.get("/api/v1/inventory/balances", headers=h_a).json() == []
    pos = client.get("/api/v1/procurement/purchase-orders", headers=h_a).json()
    assert pos[0]["status"] == "approved"
    assert all(Decimal(ln["received_qty"]) == Decimal("0.0000") for ln in pos[0]["lines"])


def test_single_leg_transfer_reversal_rejected_and_issue_reversal_preserves_wac(client: TestClient) -> None:
    h_a, _ = _auth_company(client, "inv_trf@example.com", "Owner A", "INV-TRF", "Transfer Co")
    ids = _seed_basic_entities(client, h_a, "T1")
    wh2 = client.post(
        "/api/v1/warehouses",
        headers=h_a,
        json={"code": "WH-T2", "name_en": "Site Store T2"},
    )
    assert wh2.status_code == 201, wh2.text
    wh2_id = wh2.json()["id"]

    # Receive 100 @ 20.00 into WH1
    r = client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "100",
            "unit_cost": "20.00",
            "currency_code": "EGP",
            "idempotency_key": "trf-r1",
        },
    )
    assert r.status_code == 201, r.text

    # Transfer 40 from WH1 -> WH2
    trf = client.post(
        "/api/v1/inventory/transfers",
        headers=h_a,
        json={
            "from_warehouse_id": ids["warehouse_id"],
            "to_warehouse_id": wh2_id,
            "material_id": ids["material_id"],
            "quantity": "40",
            "idempotency_key": "trf-1",
        },
    )
    assert trf.status_code == 201, trf.text
    mv_out, mv_in = trf.json()[0], trf.json()[1]

    # Standalone reversal of either transfer leg must return 409 and leave balances intact
    rev_out = client.post(
        f"/api/v1/inventory/movements/{mv_out['id']}/reverse",
        headers=h_a,
        json={"reason": "Should fail", "idempotency_key": "trf-rev-out"},
    )
    assert rev_out.status_code == 409, rev_out.text
    rev_in = client.post(
        f"/api/v1/inventory/movements/{mv_in['id']}/reverse",
        headers=h_a,
        json={"reason": "Should fail", "idempotency_key": "trf-rev-in"},
    )
    assert rev_in.status_code == 409, rev_in.text
    assert Decimal(_get_balance(client, h_a, ids["warehouse_id"], ids["material_id"])["quantity"]) == Decimal("60.0000")
    assert Decimal(_get_balance(client, h_a, wh2_id, ids["material_id"])["quantity"]) == Decimal("40.0000")

    # Issue 10 from WH1 (qty=50, WAC=20), then reverse that issue -> qty=60, WAC=20
    iss = client.post(
        "/api/v1/inventory/issues",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "10",
            "idempotency_key": "trf-iss-1",
        },
    )
    assert iss.status_code == 201, iss.text
    rev_iss = client.post(
        f"/api/v1/inventory/movements/{iss.json()['id']}/reverse",
        headers=h_a,
        json={"reason": "Returned unused issue", "idempotency_key": "trf-rev-iss-1"},
    )
    assert rev_iss.status_code == 201, rev_iss.text
    bal_after = _get_balance(client, h_a, ids["warehouse_id"], ids["material_id"])
    assert Decimal(bal_after["quantity"]) == Decimal("60.0000")
    assert Decimal(bal_after["avg_unit_cost"]) == Decimal("20.0000")

    # Double reversal of same issue movement must be rejected with 409
    rev_iss_dup = client.post(
        f"/api/v1/inventory/movements/{iss.json()['id']}/reverse",
        headers=h_a,
        json={"reason": "Duplicate reversal", "idempotency_key": "trf-rev-iss-2"},
    )
    assert rev_iss_dup.status_code == 409, rev_iss_dup.text


def test_transfer_and_adjustment_currency_mismatch_guards(client: TestClient) -> None:
    h_a, _ = _auth_company(
        client, "inv_cmix@example.com", "Owner A", "INV-CMIX", "Currency Mix Co", base_currency_code="EGP"
    )
    ids = _seed_basic_entities(client, h_a, "CM1")
    wh2 = client.post(
        "/api/v1/warehouses",
        headers=h_a,
        json={"code": "WH-CM2", "name_en": "Warehouse USD"},
    )
    assert wh2.status_code == 201, wh2.text
    wh2_id = wh2.json()["id"]

    # Seed WH1 in EGP and WH2 in USD
    assert client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "10",
            "unit_cost": "100.00",
            "currency_code": "EGP",
            "idempotency_key": "cmix-r1",
        },
    ).status_code == 201
    assert client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": wh2_id,
            "material_id": ids["material_id"],
            "quantity": "10",
            "unit_cost": "5.00",
            "currency_code": "USD",
            "idempotency_key": "cmix-r2",
        },
    ).status_code == 201

    # Transfer EGP -> USD must return 409
    trf = client.post(
        "/api/v1/inventory/transfers",
        headers=h_a,
        json={
            "from_warehouse_id": ids["warehouse_id"],
            "to_warehouse_id": wh2_id,
            "material_id": ids["material_id"],
            "quantity": "2",
            "idempotency_key": "cmix-trf",
        },
    )
    assert trf.status_code == 409, trf.text

    # Adjustment in EUR on EGP balance must return 409
    adj = client.post(
        "/api/v1/inventory/adjustments",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "direction": "in",
            "quantity": "2",
            "unit_cost": "50.00",
            "currency_code": "EUR",
            "reason": "Cross currency adjustment",
            "idempotency_key": "cmix-adj",
        },
    )
    assert adj.status_code == 409, adj.text


def test_posting_order_guard_ignores_future_occurred_at(client: TestClient) -> None:
    """An earlier movement with a future business date must NOT block reversing a later posting."""
    from datetime import datetime, timedelta, timezone

    h_a, _ = _auth_company(client, "inv_ord@example.com", "Owner A", "INV-ORD", "Order Co")
    ids = _seed_basic_entities(client, h_a, "OR1")

    future_dt = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    past_dt = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()

    # Posted FIRST with future occurred_at (MOV-000001)
    r1 = client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "10",
            "unit_cost": "100.00",
            "currency_code": "EGP",
            "occurred_at": future_dt,
            "idempotency_key": "ord-r1",
        },
    )
    assert r1.status_code == 201, r1.text

    # Posted SECOND with past occurred_at (MOV-000002) — this IS the latest ledger posting
    r2 = client.post(
        "/api/v1/inventory/receipts",
        headers=h_a,
        json={
            "warehouse_id": ids["warehouse_id"],
            "material_id": ids["material_id"],
            "quantity": "10",
            "unit_cost": "200.00",
            "currency_code": "EGP",
            "occurred_at": past_dt,
            "idempotency_key": "ord-r2",
        },
    )
    assert r2.status_code == 201, r2.text

    # Reversing r2 (latest posting) must SUCCEED and restore WAC to 100.00
    rev2 = client.post(
        f"/api/v1/inventory/movements/{r2.json()['id']}/reverse",
        headers=h_a,
        json={"reason": "Latest ledger entry", "idempotency_key": "ord-rev-r2"},
    )
    assert rev2.status_code == 201, rev2.text
    bal = _get_balance(client, h_a, ids["warehouse_id"], ids["material_id"])
    assert Decimal(bal["quantity"]) == Decimal("10.0000")
    assert Decimal(bal["avg_unit_cost"]) == Decimal("100.0000")


def test_missing_company_settings_returns_400_and_audit_metadata_recorded(db_session) -> None:
    import pytest
    from fastapi import HTTPException

    from app.models.company import Company, User
    from app.models.finance import Currency
    from app.models.materials import Material, UnitOfMeasure, Warehouse
    from app.models.system import AuditLog
    from app.schemas.materials import StockIssueRequest, StockReceiptRequest
    from app.services import materials as mat_svc
    from sqlalchemy import select

    if not db_session.get(Currency, "EGP"):
        db_session.add(Currency(code="EGP", name_en="Egyptian Pound", symbol="EGP", decimal_places=2))
    company = Company(code="NO-SET-CO", name_en="No Settings Co")
    user = User(email="noset@example.com", full_name="NoSet User", password_hash="x", is_active=True)
    db_session.add_all([company, user])
    db_session.flush()

    uom = UnitOfMeasure(company_id=company.id, code="PCS", name_en="Piece")
    db_session.add(uom)
    db_session.flush()
    mat = Material(company_id=company.id, code="MAT-NS1", name_en="Bolt", unit_id=uom.id)
    wh = Warehouse(company_id=company.id, code="WH-NS1", name_en="Main")
    db_session.add_all([mat, wh])
    db_session.commit()

    # Issue without CompanySettings must raise 400 (no silent EGP fallback)
    with pytest.raises(HTTPException) as exc:
        mat_svc.issue_stock(
            db_session,
            company_id=company.id,
            actor_user_id=user.id,
            payload=StockIssueRequest(
                warehouse_id=wh.id,
                material_id=mat.id,
                quantity=Decimal("1"),
                idempotency_key="noset-iss-1",
            ),
        )
    assert exc.value.status_code == 400

    # Receipt with reference_type/reference_id records structured audit metadata
    import uuid
    ref_id = uuid.uuid4()
    mv = mat_svc.receive_stock(
        db_session,
        company_id=company.id,
        actor_user_id=user.id,
        payload=StockReceiptRequest(
            warehouse_id=wh.id,
            material_id=mat.id,
            quantity=Decimal("5"),
            unit_cost=Decimal("10.00"),
            currency_code="EGP",
            reference_type="goods_receipt",
            reference_id=ref_id,
            idempotency_key="noset-rcv-1",
        ),
    )
    audit = db_session.scalar(
        select(AuditLog).where(
            AuditLog.company_id == company.id,
            AuditLog.entity_id == mv.id,
            AuditLog.action == "inventory.receipt",
        )
    )
    assert audit is not None
    assert audit.metadata_json["reference_type"] == "goods_receipt"
    assert audit.metadata_json["reference_id"] == str(ref_id)
