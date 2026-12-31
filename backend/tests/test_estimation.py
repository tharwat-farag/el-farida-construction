from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services.estimation_calculator import (
    ComponentInput,
    ItemInput,
    calculate_component,
    calculate_estimate,
)


def _register_and_login(
    client: TestClient,
    email: str,
    full_name: str,
    company_name: str,
    company_code: str,
) -> tuple[dict[str, str], str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!123",
            "full_name": full_name,
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["tokens"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    comp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "code": company_code,
            "name_en": company_name,
            "base_currency_code": "EGP",
        },
    )
    assert comp.status_code == 201, comp.text
    company_id = comp.json()["id"]
    sw = client.post(f"/api/v1/companies/{company_id}/switch", headers=headers)
    assert sw.status_code == 200, sw.text
    return headers, company_id


def _create_project(client: TestClient, headers: dict[str, str], name: str = "Tower A") -> str:
    resp = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": name,
            "activity": "contracting",
            "currency_code": "EGP",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


# --- Pure Calculation Engine Tests (Decimal only) ---
def test_calculator_material_wastage_and_equipment() -> None:
    mat = calculate_component(
        ComponentInput(
            component_type="material",
            quantity=Decimal("10"),
            unit_rate=Decimal("150"),
            wastage_percent=Decimal("5"),
        )
    )
    assert mat.adjusted_quantity == Decimal("10.5000")
    assert mat.amount == Decimal("1575.0000")

    eqp = calculate_component(
        ComponentInput(
            component_type="equipment",
            quantity=Decimal("2"),
            unit_rate=Decimal("500"),
            rental_duration=Decimal("3"),
            operating_cost=Decimal("200"),
        )
    )
    assert eqp.adjusted_quantity == Decimal("6.0000")
    assert eqp.amount == Decimal("3200.0000")


def test_calculator_markup_vs_margin_and_tax() -> None:
    items = [
        # Simple item: 100 * 50 = 5,000
        ItemInput(quantity=Decimal("100"), unit_cost=Decimal("50")),
        # Detailed item: BOQ qty 10 * (mat 10.5*100 + labor 2*200 + eqp 1*50*2+100 + sub 1*300)
        # Per unit = 1050 + 400 + 200 + 300 = 1950; Total = 19,500
        ItemInput(
            quantity=Decimal("10"),
            unit_cost=Decimal("0"),
            components=[
                ComponentInput("material", Decimal("10"), Decimal("100"), wastage_percent=Decimal("5")),
                ComponentInput("labor", Decimal("2"), Decimal("200")),
                ComponentInput("equipment", Decimal("1"), Decimal("50"), rental_duration=Decimal("2"), operating_cost=Decimal("100")),
                ComponentInput("subcontractor", Decimal("1"), Decimal("300")),
            ],
        ),
    ]
    # Direct = 24,500
    # Overhead 10% = 2,450; Contingency 5% = 1,225; Pre-tax = 28,175
    res_markup = calculate_estimate(
        items,
        overhead_percent=Decimal("10"),
        contingency_percent=Decimal("5"),
        profit_percent=Decimal("20"),
        profit_method="markup",
        tax_applicable=True,
        tax_percent=Decimal("14"),
        tax_base="selling_price",
    )
    assert res_markup.direct_cost == Decimal("24500.0000")
    assert res_markup.overhead_amount == Decimal("2450.0000")
    assert res_markup.contingency_amount == Decimal("1225.0000")
    assert res_markup.pre_tax_total == Decimal("28175.0000")
    assert res_markup.profit_amount == Decimal("5635.0000")
    assert res_markup.selling_price_before_tax == Decimal("33810.0000")
    assert res_markup.tax_amount == Decimal("4733.4000")
    assert res_markup.final_total == Decimal("38543.4000")

    # Gross margin 20%: profit = pre_tax * 20 / 80 = 7,043.75
    res_margin = calculate_estimate(
        items,
        overhead_percent=Decimal("10"),
        contingency_percent=Decimal("5"),
        profit_percent=Decimal("20"),
        profit_method="margin",
        tax_applicable=False,
    )
    assert res_margin.profit_amount == Decimal("7043.7500")
    assert res_margin.selling_price_before_tax == Decimal("35218.7500")
    assert res_margin.gross_margin_percent == Decimal("20.0000")
    assert res_margin.tax_amount == Decimal("0.0000")
    assert res_margin.final_total == Decimal("35218.7500")


def test_calculator_rejects_invalid_margin_and_negative_values() -> None:
    with pytest.raises(ValueError, match="less than 100"):
        calculate_estimate(
            [], profit_method="margin", profit_percent=Decimal("100")
        )
    with pytest.raises(ValueError, match="negative"):
        calculate_component(
            ComponentInput("material", Decimal("-1"), Decimal("10"))
        )


# --- API End-to-End Tests ---
def test_estimate_lifecycle_immutability_revisions_templates_and_tenant_isolation(
    client: TestClient, db_session: Session
) -> None:
    h_a, _comp_a = _register_and_login(
        client, "est_a@example.com", "Owner A", "Alpha Construction", "ALPHA"
    )
    h_b, _comp_b = _register_and_login(
        client, "est_b@example.com", "Owner B", "Beta Builders", "BETA"
    )
    project_a = _create_project(client, h_a, "Villa Alpha")

    # 1. Create BOQ template in company A and apply it
    tpl = client.post(
        "/api/v1/boq-templates",
        headers=h_a,
        json={
            "code": "TPL-VILLA",
            "name": "Standard Villa Template",
            "category": "residential",
            "finish_level": "standard",
            "sections": [
                {
                    "section_code": "01-CONC",
                    "section_name": "Concrete Works",
                    "display_order": 1,
                    "items": [
                        {
                            "item_code": "CONC-01",
                            "description": "Reinforced concrete slab",
                            "unit_code": "m3",
                            "indicative_quantity": "100",
                            "display_order": 1,
                        }
                    ],
                }
            ],
        },
    )
    assert tpl.status_code == 201, tpl.text
    tpl_id = tpl.json()["id"]

    # Company B cannot access Company A's template
    assert client.get(f"/api/v1/boq-templates/{tpl_id}", headers=h_b).status_code == 404

    # Create estimate applying template
    est = client.post(
        "/api/v1/estimates",
        headers=h_a,
        json={
            "project_id": project_a,
            "title": "Villa Alpha Detailed BOQ",
            "estimate_type": "detailed_boq",
            "finish_level": "standard",
            "currency_code": "EGP",
            "overhead_percent": "10",
            "contingency_percent": "5",
            "profit_method": "markup",
            "profit_percent": "15",
            "tax_applicable": True,
            "tax_base": "selling_price",
            "tax_percent": "14",
            "template_id": tpl_id,
        },
    )
    assert est.status_code == 201, est.text
    est_id = est.json()["id"]
    assert est.json()["estimate_number"] == "EST-000001"
    assert len(est.json()["sections"]) == 1
    item_id = est.json()["sections"][0]["items"][0]["id"]

    # Cross-tenant access denied
    assert client.get(f"/api/v1/estimates/{est_id}", headers=h_b).status_code == 404

    # Add material component with 10% wastage
    comp = client.post(
        f"/api/v1/boq-items/{item_id}/components",
        headers=h_a,
        json={
            "component_type": "material",
            "description": "Ready-mix concrete C30",
            "unit_code": "m3",
            "quantity": "1",
            "wastage_percent": "10",
            "unit_rate": "1000",
        },
    )
    assert comp.status_code == 201, comp.text
    assert Decimal(comp.json()["amount"]) == Decimal("1100.0000")

    # Calculate and verify: 100 * 1100 = 110,000 direct
    calc = client.post(f"/api/v1/estimates/{est_id}/calculate", headers=h_a)
    assert calc.status_code == 200, calc.text
    assert Decimal(calc.json()["breakdown"]["direct_cost"]) == Decimal("110000.0000")

    # Approve estimate -> becomes immutable
    appr = client.post(f"/api/v1/estimates/{est_id}/approve", headers=h_a)
    assert appr.status_code == 200, appr.text
    assert appr.json()["status"] == "approved"

    # Duplicate approval blocked
    assert client.post(f"/api/v1/estimates/{est_id}/approve", headers=h_a).status_code == 409

    # Editing approved estimate blocked
    assert (
        client.patch(
            f"/api/v1/estimates/{est_id}",
            headers=h_a,
            json={"title": "Tampered"},
        ).status_code
        == 409
    )

    # Create revision 2 from approved revision 1
    rev2 = client.post(
        f"/api/v1/estimates/{est_id}/revise",
        headers=h_a,
        json={"title": "Villa Alpha BOQ Rev 2"},
    )
    assert rev2.status_code == 201, rev2.text
    rev2_id = rev2.json()["id"]
    assert rev2.json()["revision_number"] == 2
    assert rev2.json()["status"] == "draft"
    rev2_item_id = rev2.json()["sections"][0]["items"][0]["id"]

    # Modify quantity on rev2 and compare with rev1
    upd = client.patch(
        f"/api/v1/boq-items/{rev2_item_id}",
        headers=h_a,
        json={"quantity": "120"},
    )
    assert upd.status_code == 200, upd.text
    cmp_resp = client.get(
        f"/api/v1/estimates/{est_id}/revisions/compare?compare_with={rev2_id}",
        headers=h_a,
    )
    assert cmp_resp.status_code == 200, cmp_resp.text
    assert Decimal(cmp_resp.json()["direct_cost_delta"]) == Decimal("22000.0000")
    assert len(cmp_resp.json()["item_diffs"]) == 1
    assert cmp_resp.json()["item_diffs"][0]["change_type"] == "modified"

    # Both Arabic and English PDFs return valid PDF bytes
    ar_pdf = client.get(f"/api/v1/estimates/{est_id}/pdf?lang=ar", headers=h_a)
    assert ar_pdf.status_code == 200, ar_pdf.text
    assert ar_pdf.headers["content-type"] == "application/pdf"
    assert ar_pdf.content.startswith(b"%PDF-")
    en_pdf = client.get(f"/api/v1/estimates/{est_id}/pdf?lang=en", headers=h_a)
    assert en_pdf.status_code == 200, en_pdf.text
    assert en_pdf.headers["content-type"] == "application/pdf"
    assert en_pdf.content.startswith(b"%PDF-")

    # List activity
    act = client.get(f"/api/v1/estimates/{est_id}/activity", headers=h_a)
    assert act.status_code == 200
    actions = [a["action"] for a in act.json()]
    assert "estimate.create" in actions
    assert "estimate.approve" in actions
