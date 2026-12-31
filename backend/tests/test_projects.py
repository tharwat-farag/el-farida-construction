from fastapi.testclient import TestClient


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _bootstrap_company(
    client: TestClient,
    name: str,
    email: str,
    company_code: str,
    company_name: str,
) -> tuple[str, str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": name, "email": email, "password": "StrongPass1"},
    )
    assert reg.status_code == 201
    token = reg.json()["tokens"]["access_token"]
    user_id = reg.json()["user"]["id"]

    comp = client.post(
        "/api/v1/companies",
        headers=_auth(token),
        json={"code": company_code, "name_en": company_name},
    )
    assert comp.status_code == 201
    return token, comp.json()["id"], user_id


def test_contracting_and_development_projects_crud_and_customer_link(
    client: TestClient,
) -> None:
    token, _cid, user_id = _bootstrap_company(
        client, "Owner P", "proj-owner@elfarida.com", "PRJ-CO", "Project Co"
    )

    cust = client.post(
        "/api/v1/customers",
        headers=_auth(token),
        json={"name": "Horizon Developments", "customer_type": "corporate"},
    )
    assert cust.status_code == 201
    cust_id = cust.json()["id"]

    # Create Construction Contracting project (auto code)
    p1 = client.post(
        "/api/v1/projects",
        headers=_auth(token),
        json={
            "name": "New Cairo Compound Villa",
            "activity": "contracting",
            "customer_id": cust_id,
            "project_manager_id": user_id,
            "city": "New Cairo",
            "start_date": "2026-01-01",
            "expected_completion_date": "2026-12-31",
            "budget_amount": "4500000.00",
            "currency_code": "EGP",
            "contracting_details": {
                "construction_type": "turnkey",
                "building_type": "villa",
                "floors_count": 3,
                "buildings_count": 1,
                "built_up_area_sqm": "650.00",
                "contract_value": "5000000.00",
            },
        },
    )
    assert p1.status_code == 201
    p1_data = p1.json()
    assert p1_data["code"] == "PRJ-000001"
    assert p1_data["activity"] == "contracting"
    assert p1_data["customer_id"] == cust_id
    assert p1_data["contracting_details"]["floors_count"] == 3
    assert p1_data["development_details"] is None

    # Create Real Estate Development project (auto code increments)
    p2 = client.post(
        "/api/v1/projects",
        headers=_auth(token),
        json={
            "name": "El Farida Residence",
            "activity": "development",
            "city": "6th October",
            "budget_amount": "20000000.00",
            "currency_code": "EGP",
            "development_details": {
                "development_type": "residential",
                "buildings_count": 4,
                "total_units_count": 48,
                "residential_units_count": 40,
                "commercial_units_count": 8,
            },
        },
    )
    assert p2.status_code == 201
    p2_data = p2.json()
    assert p2_data["code"] == "PRJ-000002"
    assert p2_data["activity"] == "development"
    assert p2_data["development_details"]["total_units_count"] == 48
    assert p2_data["contracting_details"] is None

    # Reject mismatched activity payload
    mismatch = client.post(
        "/api/v1/projects",
        headers=_auth(token),
        json={
            "name": "Invalid Mix",
            "activity": "contracting",
            "development_details": {"total_units_count": 10},
        },
    )
    assert mismatch.status_code == 422

    # List, counts, filter, search, pagination
    listed = client.get("/api/v1/projects?page=1&page_size=1", headers=_auth(token))
    assert listed.status_code == 200
    lbody = listed.json()
    assert lbody["total"] == 2
    assert lbody["has_next_page"] is True
    assert lbody["counts"]["total"] == 2
    assert lbody["counts"]["planned"] == 2

    only_dev = client.get(
        "/api/v1/projects?activity=development", headers=_auth(token)
    ).json()
    assert only_dev["total"] == 1
    assert only_dev["items"][0]["code"] == "PRJ-000002"

    searched = client.get(
        "/api/v1/projects?search=Villa", headers=_auth(token)
    ).json()
    assert searched["total"] == 1
    assert searched["items"][0]["code"] == "PRJ-000001"

    # Update project
    upd = client.patch(
        f"/api/v1/projects/{p1_data['id']}",
        headers=_auth(token),
        json={"city": "Sheikh Zayed", "budget_amount": "4800000.00"},
    )
    assert upd.status_code == 200
    assert upd.json()["city"] == "Sheikh Zayed"
    assert upd.json()["code"] == "PRJ-000001"

    # Summary & Customer integration
    summary = client.get(
        f"/api/v1/projects/{p1_data['id']}/summary", headers=_auth(token)
    ).json()
    assert summary["members_count"] == 1
    assert summary["actual_expenses"] == "0.0000"

    cust_summary = client.get(
        f"/api/v1/customers/{cust_id}/summary", headers=_auth(token)
    ).json()
    assert cust_summary["project_count"] == 1


def test_status_transitions_archive_restore_and_audit(client: TestClient) -> None:
    token, _cid, _uid = _bootstrap_company(
        client, "Status Owner", "st-owner@elfarida.com", "ST-CO", "Status Co"
    )
    proj = client.post(
        "/api/v1/projects",
        headers=_auth(token),
        json={
            "name": "Bridge Rehab",
            "activity": "contracting",
            "start_date": "2026-02-01",
        },
    ).json()
    pid = proj["id"]

    # Invalid jump: planned -> completed blocked
    assert (
        client.post(
            f"/api/v1/projects/{pid}/status",
            headers=_auth(token),
            json={"status": "completed"},
        ).status_code
        == 409
    )

    # Valid: planned -> in_progress -> completed
    s1 = client.post(
        f"/api/v1/projects/{pid}/status",
        headers=_auth(token),
        json={"status": "in_progress", "progress_percent": "25"},
    )
    assert s1.status_code == 200
    assert s1.json()["status"] == "in_progress"

    s2 = client.post(
        f"/api/v1/projects/{pid}/status",
        headers=_auth(token),
        json={
            "status": "completed",
            "actual_completion_date": "2026-06-01",
        },
    )
    assert s2.status_code == 200
    assert s2.json()["status"] == "completed"
    assert s2.json()["progress_percent"] == "100.0000"

    # Completed cannot silently revert to planned
    assert (
        client.post(
            f"/api/v1/projects/{pid}/status",
            headers=_auth(token),
            json={"status": "planned"},
        ).status_code
        == 409
    )

    # Archive + duplicate archive blocked + restore
    arch = client.post(f"/api/v1/projects/{pid}/archive", headers=_auth(token))
    assert arch.status_code == 200
    assert arch.json()["status"] == "archived"

    assert (
        client.post(f"/api/v1/projects/{pid}/archive", headers=_auth(token)).status_code
        == 409
    )

    # Excluded from default list, visible under status=archived
    assert client.get("/api/v1/projects", headers=_auth(token)).json()["total"] == 0
    assert (
        client.get("/api/v1/projects?status=archived", headers=_auth(token)).json()[
            "total"
        ]
        == 1
    )

    restored = client.post(f"/api/v1/projects/{pid}/restore", headers=_auth(token))
    assert restored.status_code == 200
    assert restored.json()["status"] == "completed"

    # Duplicate restore blocked
    assert (
        client.post(f"/api/v1/projects/{pid}/restore", headers=_auth(token)).status_code
        == 409
    )

    activity = client.get(
        f"/api/v1/projects/{pid}/activity", headers=_auth(token)
    ).json()
    actions = [a["action"] for a in activity]
    assert actions.count("project.archive") == 1
    assert actions.count("project.restore") == 1
    assert actions.count("project.status_change") == 2


def test_project_team_rbac_and_tenant_isolation(client: TestClient) -> None:
    owner_a_token, comp_a_id, owner_a_id = _bootstrap_company(
        client, "Owner PA", "pa@elfarida.com", "PA-CO", "Company PA"
    )
    owner_b_token, _comp_b_id, owner_b_id = _bootstrap_company(
        client, "Owner PB", "pb@elfarida.com", "PB-CO", "Company PB"
    )

    cust_b = client.post(
        "/api/v1/customers",
        headers=_auth(owner_b_token),
        json={"name": "Foreign Customer"},
    ).json()

    # Cross-company customer link blocked
    assert (
        client.post(
            "/api/v1/projects",
            headers=_auth(owner_a_token),
            json={
                "name": "Bad Link",
                "activity": "contracting",
                "customer_id": cust_b["id"],
            },
        ).status_code
        == 400
    )

    proj_a = client.post(
        "/api/v1/projects",
        headers=_auth(owner_a_token),
        json={
            "name": "Secret Project A",
            "activity": "contracting",
            "project_manager_id": owner_a_id,
        },
    ).json()
    pid = proj_a["id"]

    # Cross-tenant access blocked (404)
    assert (
        client.get(f"/api/v1/projects/{pid}", headers=_auth(owner_b_token)).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/projects/{pid}/archive", headers=_auth(owner_b_token)
        ).status_code
        == 404
    )

    # Cross-company member assignment blocked
    assert (
        client.post(
            f"/api/v1/projects/{pid}/members",
            headers=_auth(owner_a_token),
            json={"user_id": owner_b_id, "project_role": "engineer"},
        ).status_code
        == 400
    )

    # Cannot remove the only project manager
    members = client.get(
        f"/api/v1/projects/{pid}/members", headers=_auth(owner_a_token)
    ).json()
    pm_member_id = members[0]["id"]
    assert (
        client.delete(
            f"/api/v1/projects/{pid}/members/{pm_member_id}",
            headers=_auth(owner_a_token),
        ).status_code
        == 409
    )

    # Invite viewer to Company A
    viewer_reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Viewer P", "email": "viewer-p@elfarida.com", "password": "StrongPass1"},
    ).json()
    viewer_token = viewer_reg["tokens"]["access_token"]
    roles = client.get(
        f"/api/v1/companies/{comp_a_id}/roles", headers=_auth(owner_a_token)
    ).json()
    viewer_role_id = next(r["id"] for r in roles if r["code"] == "viewer")
    inv = client.post(
        f"/api/v1/companies/{comp_a_id}/invitations",
        headers=_auth(owner_a_token),
        json={"email": "viewer-p@elfarida.com", "role_id": viewer_role_id},
    ).json()
    client.post(
        "/api/v1/invitations/accept",
        headers=_auth(viewer_token),
        json={"token": inv["dev_invitation_token"]},
    )
    client.post(f"/api/v1/companies/{comp_a_id}/switch", headers=_auth(viewer_token))

    assert client.get(f"/api/v1/projects/{pid}", headers=_auth(viewer_token)).status_code == 200
    assert (
        client.post(
            "/api/v1/projects",
            headers=_auth(viewer_token),
            json={"name": "Nope", "activity": "contracting"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/projects/{pid}/status",
            headers=_auth(viewer_token),
            json={"status": "in_progress"},
        ).status_code
        == 403
    )
