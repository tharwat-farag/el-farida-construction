import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_opaque_token
from app.models import CompanyInvitation, PasswordResetToken, User


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register(client: TestClient, name: str, email: str, password: str = "StrongPass1"):
    resp = client.post(
        "/api/v1/auth/register",
        json={"full_name": name, "email": email, "password": password},
    )
    return resp


def test_register_normalizes_email_hashes_password_and_rejects_duplicate(
    client: TestClient, db_session: Session
) -> None:
    resp = _register(client, "Eng. Ahmed", "  Ahmed@ElFarida.Com  ")
    assert resp.status_code == 201
    data = resp.json()
    assert data["user"]["email"] == "ahmed@elfarida.com"
    assert "password_hash" not in data["user"]
    assert "password_hash" not in str(data)

    user = db_session.scalar(select(User).where(User.email == "ahmed@elfarida.com"))
    assert user is not None
    assert user.password_hash.startswith("$argon2id$")

    dup = _register(client, "Duplicate", "ahmed@elfarida.com")
    assert dup.status_code == 409


def test_login_lockout_and_reset_counter(client: TestClient) -> None:
    _register(client, "Lock User", "lock@elfarida.com", "ValidPass1")

    for _ in range(5):
        bad = client.post(
            "/api/v1/auth/login",
            json={"email": "lock@elfarida.com", "password": "WrongPassword9"},
        )
        assert bad.status_code == 401
        assert bad.json()["error"]["message"] == "Invalid email or password."

    # 6th attempt even with valid password must be locked
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "lock@elfarida.com", "password": "ValidPass1"},
    )
    assert locked.status_code == 423

    # Unknown email returns same generic message
    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@elfarida.com", "password": "WrongPassword9"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["error"]["message"] == "Invalid email or password."


def test_refresh_rotation_reuse_detection_and_logout(client: TestClient) -> None:
    reg = _register(client, "Token User", "tokens@elfarida.com").json()
    access1 = reg["tokens"]["access_token"]
    refresh1 = reg["tokens"]["refresh_token"]

    # Rotate once
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
    assert ref.status_code == 200
    refresh2 = ref.json()["refresh_token"]
    access2 = ref.json()["access_token"]
    assert refresh2 != refresh1

    # Reusing revoked refresh1 must revoke the whole session family
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
    assert reused.status_code == 401

    # Subsequent refresh2 and access2 must now fail
    assert (
        client.post("/api/v1/auth/refresh", json={"refresh_token": refresh2}).status_code
        == 401
    )
    assert client.get("/api/v1/auth/me", headers=_auth_header(access2)).status_code == 401
    assert client.get("/api/v1/auth/me", headers=_auth_header(access1)).status_code == 401

    # Fresh login -> logout revokes session
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "tokens@elfarida.com", "password": "StrongPass1"},
    ).json()
    logout = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": login["tokens"]["refresh_token"]},
    )
    assert logout.status_code == 200
    assert (
        client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": login["tokens"]["refresh_token"]},
        ).status_code
        == 401
    )


def test_password_reset_single_use_and_revokes_sessions(
    client: TestClient, db_session: Session
) -> None:
    reg = _register(client, "Reset User", "reset@elfarida.com", "OldPass123").json()
    access = reg["tokens"]["access_token"]

    # Non-existent email still returns generic 200
    anon = client.post(
        "/api/v1/auth/forgot-password", json={"email": "ghost@elfarida.com"}
    )
    assert anon.status_code == 200
    assert anon.json()["dev_token"] is None

    forgot = client.post(
        "/api/v1/auth/forgot-password", json={"email": "reset@elfarida.com"}
    )
    assert forgot.status_code == 200
    dev_token = forgot.json()["dev_token"]
    assert dev_token is not None

    # DB stores only hash
    row = db_session.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == hash_opaque_token(dev_token)
        )
    )
    assert row is not None
    assert row.token_hash != dev_token

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": dev_token, "new_password": "NewPass456"},
    )
    assert reset.status_code == 200

    # Existing session revoked
    assert client.get("/api/v1/auth/me", headers=_auth_header(access)).status_code == 401

    # Single-use: second attempt fails
    replay = client.post(
        "/api/v1/auth/reset-password",
        json={"token": dev_token, "new_password": "AnotherPass789"},
    )
    assert replay.status_code == 400

    # Old password fails, new password works
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "reset@elfarida.com", "password": "OldPass123"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "reset@elfarida.com", "password": "NewPass456"},
        ).status_code
        == 200
    )


def test_multi_company_switch_rbac_invitations_and_last_owner(
    client: TestClient, db_session: Session
) -> None:
    owner_reg = _register(client, "Owner One", "owner@elfarida.com").json()
    owner_token = owner_reg["tokens"]["access_token"]

    other_reg = _register(client, "Outsider", "outsider@elfarida.com").json()
    other_token = other_reg["tokens"]["access_token"]

    # Create two companies
    c1 = client.post(
        "/api/v1/companies",
        headers=_auth_header(owner_token),
        json={"code": "EFC-1", "name_en": "El Farida Contracting"},
    )
    assert c1.status_code == 201
    c1_id = c1.json()["id"]

    c2 = client.post(
        "/api/v1/companies",
        headers=_auth_header(owner_token),
        json={"code": "EFC-2", "name_en": "El Farida Developments"},
    )
    assert c2.status_code == 201
    c2_id = c2.json()["id"]

    # Outsider cannot access or switch into Company 1
    assert (
        client.get(f"/api/v1/companies/{c1_id}", headers=_auth_header(other_token)).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/companies/{c1_id}/switch", headers=_auth_header(other_token)
        ).status_code
        == 403
    )

    # Owner switches between companies
    sw = client.post(
        f"/api/v1/companies/{c2_id}/switch", headers=_auth_header(owner_token)
    )
    assert sw.status_code == 200
    assert sw.json()["active_company_id"] == c2_id

    # Fetch roles for Company 1
    roles = client.get(
        f"/api/v1/companies/{c1_id}/roles", headers=_auth_header(owner_token)
    ).json()
    role_by_code = {r["code"]: r["id"] for r in roles}

    # Last owner cannot demote or deactivate self
    members = client.get(
        f"/api/v1/companies/{c1_id}/members", headers=_auth_header(owner_token)
    ).json()
    owner_membership_id = members[0]["membership_id"]

    assert (
        client.patch(
            f"/api/v1/companies/{c1_id}/members/{owner_membership_id}/role",
            headers=_auth_header(owner_token),
            json={"role_id": role_by_code["admin"]},
        ).status_code
        == 409
    )
    assert (
        client.patch(
            f"/api/v1/companies/{c1_id}/members/{owner_membership_id}/status",
            headers=_auth_header(owner_token),
            json={"is_active": False},
        ).status_code
        == 409
    )

    # Invite outsider as Viewer
    invite = client.post(
        f"/api/v1/companies/{c1_id}/invitations",
        headers=_auth_header(owner_token),
        json={"email": "outsider@elfarida.com", "role_id": role_by_code["viewer"]},
    )
    assert invite.status_code == 201
    inv_token = invite.json()["dev_invitation_token"]
    assert inv_token is not None

    # Accept invitation
    acc = client.post(
        "/api/v1/invitations/accept",
        headers=_auth_header(other_token),
        json={"token": inv_token},
    )
    assert acc.status_code == 200
    assert acc.json()["role_code"] == "viewer"

    # Single-use: accepting again fails
    assert (
        client.post(
            "/api/v1/invitations/accept",
            headers=_auth_header(other_token),
            json={"token": inv_token},
        ).status_code
        == 400
    )

    # RBAC: Viewer can read company, cannot update company or invite others
    assert (
        client.get(f"/api/v1/companies/{c1_id}", headers=_auth_header(other_token)).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/companies/{c1_id}",
            headers=_auth_header(other_token),
            json={"name_en": "Hacked Name"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/companies/{c1_id}/invitations",
            headers=_auth_header(other_token),
            json={"email": "new@elfarida.com", "role_id": role_by_code["viewer"]},
        ).status_code
        == 403
    )

    # Promote outsider to Admin, verify Admin still cannot escalate anyone to Owner
    members_after = client.get(
        f"/api/v1/companies/{c1_id}/members", headers=_auth_header(owner_token)
    ).json()
    outsider_mid = next(
        m["membership_id"] for m in members_after if m["email"] == "outsider@elfarida.com"
    )
    assert (
        client.patch(
            f"/api/v1/companies/{c1_id}/members/{outsider_mid}/role",
            headers=_auth_header(owner_token),
            json={"role_id": role_by_code["admin"]},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/companies/{c1_id}/members/{outsider_mid}/role",
            headers=_auth_header(other_token),
            json={"role_id": role_by_code["owner"]},
        ).status_code
        == 403
    )

    # Expired invitation rejected
    exp_inv = client.post(
        f"/api/v1/companies/{c1_id}/invitations",
        headers=_auth_header(owner_token),
        json={"email": "expired@elfarida.com", "role_id": role_by_code["viewer"]},
    )
    assert exp_inv.status_code == 201
    exp_token = exp_inv.json()["dev_invitation_token"]
    inv_row = db_session.get(CompanyInvitation, uuid.UUID(exp_inv.json()["id"]))
    inv_row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()

    exp_user = _register(client, "Expired User", "expired@elfarida.com").json()
    exp_resp = client.post(
        "/api/v1/invitations/accept",
        headers=_auth_header(exp_user["tokens"]["access_token"]),
        json={"token": exp_token},
    )
    assert exp_resp.status_code == 400
