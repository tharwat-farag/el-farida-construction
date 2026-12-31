"""Milestone 2A — Material Requests & Approval Workflow tests."""

from datetime import date, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient


def _register_and_create_company(
    client: TestClient, email: str, full_name: str, code: str
) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": full_name},
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}
    comp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={"code": code, "name_en": f"Company {code}", "base_currency_code": "EGP"},
    )
    assert comp.status_code == 201, comp.text
    return headers, comp.json()["id"]


def _invite_and_accept(
    client: TestClient,
    owner_headers: dict[str, str],
    company_id: str,
    email: str,
    full_name: str,
    role_code: str,
) -> dict[str, str]:
    roles_resp = client.get(f"/api/v1/companies/{company_id}/roles", headers=owner_headers)
    assert roles_resp.status_code == 200, roles_resp.text
    role_id = next(r["id"] for r in roles_resp.json() if r["code"] == role_code)

    inv = client.post(
        f"/api/v1/companies/{company_id}/invitations",
        headers=owner_headers,
        json={"email": email, "role_id": role_id},
    )
    assert inv.status_code == 201, inv.text
    token = inv.json()["dev_invitation_token"]

    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": full_name},
    )
    assert reg.status_code == 201, reg.text
    user_headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}

    acc = client.post("/api/v1/invitations/accept", headers=user_headers, json={"token": token})
    assert acc.status_code == 200, acc.text

    sw = client.post(f"/api/v1/companies/{company_id}/switch", headers=user_headers)
    assert sw.status_code == 200, sw.text
    return {"Authorization": f"Bearer {sw.json()['access_token']}"}


def _seed_project_and_materials(client: TestClient, headers: dict[str, str], suffix: str) -> dict[str, str]:
    proj = client.post(
        "/api/v1/projects",
        headers=headers,
        json={"code": f"PRJ-{suffix}", "name": f"Project {suffix}", "activity": "contracting"},
    )
    assert proj.status_code == 201, proj.text
    site = client.post(
        "/api/v1/sites",
        headers=headers,
        json={"project_id": proj.json()["id"], "code": f"SITE-{suffix}", "name": f"Site {suffix}"},
    )
    assert site.status_code == 201, site.text
    uom = client.post(
        "/api/v1/units-of-measure",
        headers=headers,
        json={"code": f"BAG-{suffix}", "name_en": "Bag"},
    )
    assert uom.status_code == 201, uom.text
    m1 = client.post(
        "/api/v1/materials",
        headers=headers,
        json={"code": f"MAT-{suffix}-1", "name_en": "Cement", "unit_id": uom.json()["id"]},
    )
    assert m1.status_code == 201, m1.text
    m2 = client.post(
        "/api/v1/materials",
        headers=headers,
        json={"code": f"MAT-{suffix}-2", "name_en": "Rebar", "unit_id": uom.json()["id"]},
    )
    assert m2.status_code == 201, m2.text
    return {
        "project_id": proj.json()["id"],
        "site_id": site.json()["id"],
        "uom_id": uom.json()["id"],
        "m1_id": m1.json()["id"],
        "m2_id": m2.json()["id"],
    }


def test_material_request_full_lifecycle_return_resubmit_and_partial_approval(client: TestClient) -> None:
    h_owner, comp_a = _register_and_create_company(client, "mr_owner@example.com", "Owner MR", "MR-CO-A")
    h_other, _ = _register_and_create_company(client, "mr_other@example.com", "Other Co", "MR-CO-B")
    h_eng = _invite_and_accept(client, h_owner, comp_a, "mr_eng@example.com", "Site Engineer", "engineer")
    h_mgr = _invite_and_accept(client, h_owner, comp_a, "mr_mgr@example.com", "PM Manager", "manager")
    h_vwr = _invite_and_accept(client, h_owner, comp_a, "mr_vwr@example.com", "Viewer User", "viewer")

    ids = _seed_project_and_materials(client, h_owner, "MR1")

    # Viewer cannot create MR
    denied = client.post(
        "/api/v1/procurement/material-requests",
        headers=h_vwr,
        json={
            "project_id": ids["project_id"],
            "lines": [{"material_id": ids["m1_id"], "requested_qty": "10"}],
        },
    )
    assert denied.status_code == 403

    # Engineer creates draft MR with idempotency key
    create_payload = {
        "project_id": ids["project_id"],
        "site_id": ids["site_id"],
        "required_date": str(date.today() + timedelta(days=7)),
        "priority": "high",
        "justification": "Foundation pour next week",
        "idempotency_key": "mr-idem-001",
        "lines": [
            {"material_id": ids["m1_id"], "requested_qty": "100"},
            {"material_id": ids["m2_id"], "requested_qty": "50"},
        ],
    }
    r1 = client.post("/api/v1/procurement/material-requests", headers=h_eng, json=create_payload)
    assert r1.status_code == 201, r1.text
    mr_id = r1.json()["id"]
    assert r1.json()["status"] == "draft"
    assert r1.json()["request_number"] == "MR-000001"
    assert len(r1.json()["lines"]) == 2
    assert len(r1.json()["history"]) == 1

    # Duplicate idempotency key returns same MR without creating a second record
    r1_dup = client.post("/api/v1/procurement/material-requests", headers=h_eng, json=create_payload)
    assert r1_dup.status_code == 201
    assert r1_dup.json()["id"] == mr_id

    # Cross-company isolation: Company B cannot read or mutate Company A's MR
    assert client.get(f"/api/v1/procurement/material-requests/{mr_id}", headers=h_other).status_code == 404
    assert client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/approve", headers=h_other, json={}
    ).status_code == 404

    # Update draft
    upd = client.patch(
        f"/api/v1/procurement/material-requests/{mr_id}",
        headers=h_eng,
        json={"justification": "Updated pour schedule", "priority": "urgent"},
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["priority"] == "urgent"

    # Submit MR
    sub = client.post(f"/api/v1/procurement/material-requests/{mr_id}/submit", headers=h_eng)
    assert sub.status_code == 200, sub.text
    assert sub.json()["status"] == "submitted"

    # Cannot edit submitted MR
    bad_edit = client.patch(
        f"/api/v1/procurement/material-requests/{mr_id}",
        headers=h_eng,
        json={"priority": "low"},
    )
    assert bad_edit.status_code == 409

    # Engineer cannot approve (missing permission)
    assert client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/approve", headers=h_eng, json={}
    ).status_code == 403

    # Manager returns MR for correction
    ret = client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/return",
        headers=h_mgr,
        json={"reason": "Attach BOQ reference and verify rebar count"},
    )
    assert ret.status_code == 200, ret.text
    assert ret.json()["status"] == "returned"

    # Engineer edits returned MR and resubmits
    upd2 = client.patch(
        f"/api/v1/procurement/material-requests/{mr_id}",
        headers=h_eng,
        json={
            "lines": [
                {"material_id": ids["m1_id"], "requested_qty": "100"},
                {"material_id": ids["m2_id"], "requested_qty": "40"},
            ]
        },
    )
    assert upd2.status_code == 200, upd2.text
    sub2 = client.post(f"/api/v1/procurement/material-requests/{mr_id}/submit", headers=h_eng)
    assert sub2.status_code == 200, sub2.text
    line1_id, line2_id = sub2.json()["lines"][0]["id"], sub2.json()["lines"][1]["id"]

    # Invalid approved_qty > requested_qty rejected with 422
    bad_qty = client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/approve",
        headers=h_mgr,
        json={"lines": [{"line_id": line1_id, "approved_qty": "150"}]},
    )
    assert bad_qty.status_code == 422

    # Partial approval: line1 approved in full (100), line2 partially approved (25/40)
    appr = client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/approve",
        headers=h_mgr,
        json={
            "lines": [
                {"line_id": line1_id, "approved_qty": "100"},
                {"line_id": line2_id, "approved_qty": "25"},
            ],
            "notes": "Partial rebar approval pending budget check",
        },
    )
    assert appr.status_code == 200, appr.text
    assert appr.json()["status"] == "partially_approved"
    by_id = {ln["id"]: ln for ln in appr.json()["lines"]}
    assert Decimal(by_id[line1_id]["approved_qty"]) == Decimal("100.0000")
    assert by_id[line1_id]["line_status"] == "approved"
    assert Decimal(by_id[line2_id]["approved_qty"]) == Decimal("25.0000")
    assert by_id[line2_id]["line_status"] == "partially_approved"
    # History recorded: draft -> submitted -> returned -> submitted -> partially_approved
    assert [h["to_status"] for h in appr.json()["history"]] == [
        "draft",
        "submitted",
        "returned",
        "submitted",
        "partially_approved",
    ]

    # Duplicate approval attempt rejected with 409
    dup_appr = client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/approve", headers=h_mgr, json={}
    )
    assert dup_appr.status_code == 409


def test_self_approval_blocked_full_approval_and_reject(client: TestClient) -> None:
    h_owner, comp_a = _register_and_create_company(client, "mr_self@example.com", "Self Owner", "MR-SELF")
    h_mgr = _invite_and_accept(client, h_owner, comp_a, "mr_self_mgr@example.com", "Manager", "manager")
    ids = _seed_project_and_materials(client, h_owner, "MS1")

    # Owner creates & submits their own MR
    mr = client.post(
        "/api/v1/procurement/material-requests",
        headers=h_owner,
        json={
            "project_id": ids["project_id"],
            "lines": [{"material_id": ids["m1_id"], "requested_qty": "20"}],
        },
    )
    assert mr.status_code == 201, mr.text
    mr_id = mr.json()["id"]
    assert client.post(f"/api/v1/procurement/material-requests/{mr_id}/submit", headers=h_owner).status_code == 200

    # Owner cannot self-approve, self-reject, or self-return
    assert client.post(f"/api/v1/procurement/material-requests/{mr_id}/approve", headers=h_owner, json={}).status_code == 403
    assert client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/reject", headers=h_owner, json={"reason": "Self reject"}
    ).status_code == 403
    assert client.post(
        f"/api/v1/procurement/material-requests/{mr_id}/return", headers=h_owner, json={"reason": "Self return"}
    ).status_code == 403

    # Manager approves in full
    full_appr = client.post(f"/api/v1/procurement/material-requests/{mr_id}/approve", headers=h_mgr, json={})
    assert full_appr.status_code == 200, full_appr.text
    assert full_appr.json()["status"] == "approved"
    assert Decimal(full_appr.json()["lines"][0]["approved_qty"]) == Decimal("20.0000")

    # Second MR rejected by manager
    mr2 = client.post(
        "/api/v1/procurement/material-requests",
        headers=h_owner,
        json={
            "project_id": ids["project_id"],
            "lines": [{"material_id": ids["m2_id"], "requested_qty": "15"}],
        },
    )
    assert mr2.status_code == 201
    mr2_id = mr2.json()["id"]
    assert client.post(f"/api/v1/procurement/material-requests/{mr2_id}/submit", headers=h_owner).status_code == 200
    rej = client.post(
        f"/api/v1/procurement/material-requests/{mr2_id}/reject",
        headers=h_mgr,
        json={"reason": "Not required for current phase"},
    )
    assert rej.status_code == 200, rej.text
    assert rej.json()["status"] == "rejected"
    assert rej.json()["rejection_reason"] == "Not required for current phase"
    assert Decimal(rej.json()["lines"][0]["approved_qty"]) == Decimal("0.0000")

    # List filter returns correct counts
    lst = client.get(
        f"/api/v1/procurement/material-requests?project_id={ids['project_id']}&status=rejected",
        headers=h_owner,
    )
    assert lst.status_code == 200
    assert lst.json()["total"] == 1
    assert lst.json()["items"][0]["id"] == mr2_id
