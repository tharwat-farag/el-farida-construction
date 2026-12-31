import uuid
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Project


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_and_create_company(
    client: TestClient,
    name: str,
    email: str,
    company_code: str,
    company_name: str,
) -> tuple[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": name, "email": email, "password": "StrongPass1"},
    )
    assert reg.status_code == 201
    token = reg.json()["tokens"]["access_token"]

    comp = client.post(
        "/api/v1/companies",
        headers=_auth(token),
        json={"code": company_code, "name_en": company_name},
    )
    assert comp.status_code == 201
    company_id = comp.json()["id"]
    return token, company_id


def test_customer_crud_search_filter_pagination_and_audit(client: TestClient) -> None:
    token, _cid = _register_and_create_company(
        client, "Owner A", "cust-owner-a@elfarida.com", "CUSTCO-A", "Company A"
    )

    # Create individual customer (auto code)
    c1 = client.post(
        "/api/v1/customers",
        headers=_auth(token),
        json={
            "name": "Karim Mansour",
            "customer_type": "individual",
            "email": "Karim@Example.com",
            "phone": "+201001112233",
            "city": "Cairo",
            "category": "vip",
            "preferred_currency_code": "EGP",
            "credit_limit": "50000.00",
            "tags": ["residential", "priority"],
        },
    )
    assert c1.status_code == 201
    c1_data = c1.json()
    assert c1_data["code"] == "CUST-0001"
    assert c1_data["email"] == "karim@example.com"
    assert c1_data["status"] == "active"

    # Create corporate customer with explicit code
    c2 = client.post(
        "/api/v1/customers",
        headers=_auth(token),
        json={
            "code": "CORP-900",
            "name": "Nile Holdings Ltd",
            "customer_type": "corporate",
            "email": "karim@example.com",  # Duplicate email allowed (no global uniqueness)
            "phone": "+201009998877",
            "category": "developer",
            "status": "lead",
        },
    )
    assert c2.status_code == 201
    assert c2.json()["code"] == "CORP-900"

    # Duplicate code in same company rejected
    dup = client.post(
        "/api/v1/customers",
        headers=_auth(token),
        json={"code": "CORP-900", "name": "Another Corp"},
    )
    assert dup.status_code == 409

    # List + pagination
    listed = client.get(
        "/api/v1/customers?page=1&page_size=1", headers=_auth(token)
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 2
    assert listed.json()["total_pages"] == 2
    assert listed.json()["has_next_page"] is True
    assert len(listed.json()["items"]) == 1

    # Search
    searched = client.get(
        "/api/v1/customers?search=Mansour", headers=_auth(token)
    )
    assert searched.status_code == 200
    assert searched.json()["total"] == 1
    assert searched.json()["items"][0]["id"] == c1_data["id"]

    # Filter by type & status
    filtered = client.get(
        "/api/v1/customers?customer_type=corporate&status=lead", headers=_auth(token)
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["code"] == "CORP-900"

    # Get single customer
    fetched = client.get(
        f"/api/v1/customers/{c1_data['id']}", headers=_auth(token)
    )
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Karim Mansour"

    # Update customer
    updated = client.patch(
        f"/api/v1/customers/{c1_data['id']}",
        headers=_auth(token),
        json={"city": "Alexandria", "payment_terms": "Net 30"},
    )
    assert updated.status_code == 200
    assert updated.json()["city"] == "Alexandria"
    assert updated.json()["payment_terms"] == "Net 30"

    # Summary & activity endpoints
    summary = client.get(
        f"/api/v1/customers/{c1_data['id']}/summary", headers=_auth(token)
    )
    assert summary.status_code == 200
    assert summary.json()["project_count"] == 0

    activity = client.get(
        f"/api/v1/customers/{c1_data['id']}/activity", headers=_auth(token)
    )
    assert activity.status_code == 200
    actions = [a["action"] for a in activity.json()]
    assert "customer.create" in actions
    assert "customer.update" in actions

    # Archive (soft delete) customer without dependencies
    archived = client.delete(
        f"/api/v1/customers/{c2.json()['id']}", headers=_auth(token)
    )
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"
    assert archived.json()["deleted_at"] is not None

    # Archived excluded from default list, included when include_archived=true
    default_list = client.get("/api/v1/customers", headers=_auth(token))
    assert default_list.json()["total"] == 1
    all_list = client.get(
        "/api/v1/customers?include_archived=true", headers=_auth(token)
    )
    assert all_list.json()["total"] == 2


def test_customer_security_rbac_and_tenant_isolation(client: TestClient) -> None:
    # Unauthenticated request rejected
    assert client.get("/api/v1/customers").status_code == 401

    owner_a_token, comp_a_id = _register_and_create_company(
        client, "Owner A2", "owner-a2@elfarida.com", "TEN-A", "Tenant A"
    )
    owner_b_token, _comp_b_id = _register_and_create_company(
        client, "Owner B2", "owner-b2@elfarida.com", "TEN-B", "Tenant B"
    )

    cust_a = client.post(
        "/api/v1/customers",
        headers=_auth(owner_a_token),
        json={"name": "Secret Client A", "email": "client@shared-email.com"},
    ).json()

    # Same email allowed in different company
    cust_b = client.post(
        "/api/v1/customers",
        headers=_auth(owner_b_token),
        json={"name": "Client B", "email": "client@shared-email.com"},
    )
    assert cust_b.status_code == 201

    # Owner B cannot read/update/delete Owner A's customer
    assert (
        client.get(
            f"/api/v1/customers/{cust_a['id']}", headers=_auth(owner_b_token)
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/customers/{cust_a['id']}",
            headers=_auth(owner_b_token),
            json={"name": "Tampered"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/customers/{cust_a['id']}", headers=_auth(owner_b_token)
        ).status_code
        == 404
    )

    # Viewer role can read customers, cannot create/update/delete
    viewer_reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Viewer User", "email": "viewer-c@elfarida.com", "password": "StrongPass1"},
    ).json()
    viewer_token = viewer_reg["tokens"]["access_token"]

    roles = client.get(
        f"/api/v1/companies/{comp_a_id}/roles", headers=_auth(owner_a_token)
    ).json()
    viewer_role_id = next(r["id"] for r in roles if r["code"] == "viewer")

    inv = client.post(
        f"/api/v1/companies/{comp_a_id}/invitations",
        headers=_auth(owner_a_token),
        json={"email": "viewer-c@elfarida.com", "role_id": viewer_role_id},
    ).json()
    client.post(
        "/api/v1/invitations/accept",
        headers=_auth(viewer_token),
        json={"token": inv["dev_invitation_token"]},
    )
    client.post(
        f"/api/v1/companies/{comp_a_id}/switch", headers=_auth(viewer_token)
    )

    assert client.get("/api/v1/customers", headers=_auth(viewer_token)).status_code == 200
    assert (
        client.post(
            "/api/v1/customers",
            headers=_auth(viewer_token),
            json={"name": "Unauthorized Client"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/customers/{cust_a['id']}",
            headers=_auth(viewer_token),
            json={"name": "Nope"},
        ).status_code
        == 403
    )
    assert (
        client.delete(
            f"/api/v1/customers/{cust_a['id']}", headers=_auth(viewer_token)
        ).status_code
        == 403
    )


def test_customer_archive_blocked_by_linked_project(
    client: TestClient, db_session: Session
) -> None:
    token, company_id = _register_and_create_company(
        client, "Owner Dep", "dep-owner@elfarida.com", "DEP-CO", "Dep Company"
    )
    cust = client.post(
        "/api/v1/customers",
        headers=_auth(token),
        json={"name": "Client With Project"},
    ).json()

    db_session.add(
        Project(
            company_id=uuid.UUID(company_id),
            code="PRJ-LINK",
            name="Linked Contracting Project",
            activity="contracting",
            customer_id=uuid.UUID(cust["id"]),
            currency_code="EGP",
            budget_amount=Decimal("1000000.0000"),
        )
    )
    db_session.commit()

    # Must block archive with 409 Conflict
    resp = client.delete(
        f"/api/v1/customers/{cust['id']}", headers=_auth(token)
    )
    assert resp.status_code == 409

    # Linked projects endpoint returns it
    projects = client.get(
        f"/api/v1/customers/{cust['id']}/projects", headers=_auth(token)
    )
    assert projects.status_code == 200
    assert len(projects.json()) == 1
    assert projects.json()[0]["code"] == "PRJ-LINK"


def test_customer_validation_rejects_invalid_inputs(client: TestClient) -> None:
    token, _cid = _register_and_create_company(
        client, "Val Owner", "val-owner@elfarida.com", "VAL-CO", "Val Company"
    )

    assert (
        client.post(
            "/api/v1/customers",
            headers=_auth(token),
            json={"name": "X"},  # too short
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/customers",
            headers=_auth(token),
            json={"name": "Bad Credit", "credit_limit": "-10"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/customers",
            headers=_auth(token),
            json={"name": "Bad Email", "email": "not-an-email"},
        ).status_code
        == 422
    )


def test_archive_idempotency_and_restore_lifecycle(client: TestClient) -> None:
    owner_a_token, comp_a_id = _register_and_create_company(
        client, "Restore Owner", "restore-owner@elfarida.com", "RST-A", "Restore Co A"
    )
    owner_b_token, _comp_b_id = _register_and_create_company(
        client, "Restore Other", "restore-other@elfarida.com", "RST-B", "Restore Co B"
    )

    created = client.post(
        "/api/v1/customers",
        headers=_auth(owner_a_token),
        json={"name": "Camp", "email": "camp@elfarida.com", "phone": "01023595525"},
    )
    assert created.status_code == 201
    cid = created.json()["id"]
    code = created.json()["code"]

    # First archive succeeds
    arch1 = client.delete(f"/api/v1/customers/{cid}", headers=_auth(owner_a_token))
    assert arch1.status_code == 200
    assert arch1.json()["status"] == "archived"

    # Second archive rejected (prevents duplicate customer.archive audit log)
    arch2 = client.delete(f"/api/v1/customers/{cid}", headers=_auth(owner_a_token))
    assert arch2.status_code == 409

    # Cross-tenant restore rejected
    assert (
        client.post(
            f"/api/v1/customers/{cid}/restore", headers=_auth(owner_b_token)
        ).status_code
        == 404
    )

    # Viewer cannot restore
    viewer_reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Viewer R", "email": "viewer-r@elfarida.com", "password": "StrongPass1"},
    ).json()
    viewer_token = viewer_reg["tokens"]["access_token"]
    roles = client.get(
        f"/api/v1/companies/{comp_a_id}/roles", headers=_auth(owner_a_token)
    ).json()
    viewer_role_id = next(r["id"] for r in roles if r["code"] == "viewer")
    inv = client.post(
        f"/api/v1/companies/{comp_a_id}/invitations",
        headers=_auth(owner_a_token),
        json={"email": "viewer-r@elfarida.com", "role_id": viewer_role_id},
    ).json()
    client.post(
        "/api/v1/invitations/accept",
        headers=_auth(viewer_token),
        json={"token": inv["dev_invitation_token"]},
    )
    client.post(f"/api/v1/companies/{comp_a_id}/switch", headers=_auth(viewer_token))
    assert (
        client.post(
            f"/api/v1/customers/{cid}/restore", headers=_auth(viewer_token)
        ).status_code
        == 403
    )

    # Restore succeeds and preserves code/details
    restored = client.post(
        f"/api/v1/customers/{cid}/restore", headers=_auth(owner_a_token)
    )
    assert restored.status_code == 200
    rdata = restored.json()
    assert rdata["code"] == code
    assert rdata["name"] == "Camp"
    assert rdata["email"] == "camp@elfarida.com"
    assert rdata["status"] == "active"
    assert rdata["is_active"] is True
    assert rdata["deleted_at"] is None

    # Second restore rejected
    assert (
        client.post(
            f"/api/v1/customers/{cid}/restore", headers=_auth(owner_a_token)
        ).status_code
        == 409
    )

    # Audit log has exactly one archive and one restore
    activity = client.get(
        f"/api/v1/customers/{cid}/activity", headers=_auth(owner_a_token)
    ).json()
    actions = [a["action"] for a in activity]
    assert actions.count("customer.archive") == 1
    assert actions.count("customer.restore") == 1

    # Appears in active list, absent from archived filter
    active_list = client.get("/api/v1/customers", headers=_auth(owner_a_token)).json()
    assert active_list["total"] == 1
    archived_list = client.get(
        "/api/v1/customers?status=archived", headers=_auth(owner_a_token)
    ).json()
    assert archived_list["total"] == 0
