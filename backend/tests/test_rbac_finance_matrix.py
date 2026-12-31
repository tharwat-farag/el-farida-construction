"""Phase 12.1 — RBAC Permission Matrix & Finance Authorization Regression Tests."""

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rbac import (
    DEFAULT_ROLE_TEMPLATES,
    PERMISSION_DEFINITIONS,
    sync_all_company_roles,
)
from app.models.company import Company, CompanyUser, Role, User


REPORTED_PERMISSIONS = {
    "periods.read",
    "accounts.read",
    "accounts.manage",
    "budgets.read",
    "expenses.read",
    "reports.financial",
    "journals.read",
}


def test_reported_permissions_exist_in_central_registry() -> None:
    defined = {code for code, _mod, _desc in PERMISSION_DEFINITIONS}
    missing = REPORTED_PERMISSIONS - defined
    assert not missing, f"Missing permissions in registry: {missing}"


def test_role_permission_matrix_least_privilege() -> None:
    owner_perms = set(DEFAULT_ROLE_TEMPLATES["owner"][3])
    admin_perms = set(DEFAULT_ROLE_TEMPLATES["admin"][3])
    accountant_perms = set(DEFAULT_ROLE_TEMPLATES["accountant"][3])
    engineer_perms = set(DEFAULT_ROLE_TEMPLATES["engineer"][3])
    viewer_perms = set(DEFAULT_ROLE_TEMPLATES["viewer"][3])

    assert REPORTED_PERMISSIONS.issubset(owner_perms)
    assert REPORTED_PERMISSIONS.issubset(admin_perms)
    assert REPORTED_PERMISSIONS.issubset(accountant_perms)

    # Least privilege: engineer & viewer must NOT get finance management/posting rights
    for restricted in ("accounts.manage", "journals.post", "journals.reverse", "periods.close", "periods.reopen"):
        assert restricted not in engineer_perms
        assert restricted not in viewer_perms

    # Accountant does not get destructive/elevated period reopen or diagnostics manage
    assert "periods.reopen" not in accountant_perms
    assert "diagnostics.manage" not in accountant_perms


def test_finance_rbac_enforcement_and_sync(client: TestClient, db_session: Session) -> None:
    # Register Owner and create company
    reg_o = client.post(
        "/api/v1/auth/register",
        json={"email": "rbac_owner@example.com", "password": "StrongPassword!123", "full_name": "RBAC Owner"},
    )
    assert reg_o.status_code == 201, reg_o.text
    h_owner = {"Authorization": f"Bearer {reg_o.json()['tokens']['access_token']}"}
    comp = client.post(
        "/api/v1/companies",
        headers=h_owner,
        json={"code": "RBACCO", "name_en": "RBAC Co", "base_currency_code": "EGP"},
    )
    assert comp.status_code == 201, comp.text
    company_id = comp.json()["id"]

    # Register Viewer user and add directly with viewer role
    reg_v = client.post(
        "/api/v1/auth/register",
        json={"email": "rbac_viewer@example.com", "password": "StrongPassword!123", "full_name": "RBAC Viewer"},
    )
    assert reg_v.status_code == 201, reg_v.text
    h_viewer = {"Authorization": f"Bearer {reg_v.json()['tokens']['access_token']}"}
    viewer_user = db_session.scalar(select(User).where(User.email == "rbac_viewer@example.com"))
    viewer_role = db_session.scalar(
        select(Role).where(Role.company_id == db_session.scalar(select(Company.id).where(Company.code == "RBACCO")), Role.code == "viewer")
    )
    assert viewer_user and viewer_role
    db_session.add(
        CompanyUser(
            company_id=viewer_role.company_id,
            user_id=viewer_user.id,
            role_id=viewer_role.id,
            is_active=True,
        )
    )
    db_session.commit()

    # Ensure sync_all_company_roles is idempotent
    assert sync_all_company_roles(db_session) >= 1

    # Owner succeeds on all reported Finance read & manage endpoints
    assert client.get("/api/v1/finance/periods", headers=h_owner).status_code == 200
    assert client.get("/api/v1/finance/accounts", headers=h_owner).status_code == 200
    assert client.get("/api/v1/finance/budgets", headers=h_owner).status_code == 200
    assert client.get("/api/v1/finance/expenses", headers=h_owner).status_code == 200
    assert client.get("/api/v1/finance/reports/trial-balance", headers=h_owner).status_code == 200
    assert client.get("/api/v1/finance/journals", headers=h_owner).status_code == 200
    assert client.post("/api/v1/finance/accounts/seed", headers=h_owner).status_code == 200

    # Switch viewer into company and verify 403 on all restricted finance endpoints
    sw_v = client.post(f"/api/v1/companies/{company_id}/switch", headers=h_viewer)
    assert sw_v.status_code == 200, sw_v.text
    for path in (
        "/api/v1/finance/periods",
        "/api/v1/finance/accounts",
        "/api/v1/finance/budgets",
        "/api/v1/finance/expenses",
        "/api/v1/finance/reports/trial-balance",
        "/api/v1/finance/journals",
    ):
        resp = client.get(path, headers=h_viewer)
        assert resp.status_code == 403, f"Expected 403 for viewer on {path}, got {resp.status_code}"
    assert client.post("/api/v1/finance/accounts/seed", headers=h_viewer).status_code == 403
