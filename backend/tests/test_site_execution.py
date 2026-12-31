from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient


def _setup(client: TestClient, email: str, code: str, name: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": f"User {code}"},
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}
    comp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={"code": code, "name_en": name, "base_currency_code": "EGP"},
    )
    assert comp.status_code == 201, comp.text
    return headers


def test_site_execution_end_to_end(client: TestClient) -> None:
    h_a = _setup(client, "exec_a@example.com", "EX-CO-A", "Exec Alpha")
    h_b = _setup(client, "exec_b@example.com", "EX-CO-B", "Exec Beta")

    proj = client.post("/api/v1/projects", headers=h_a, json={"name": "Bridge A", "activity": "contracting", "currency_code": "EGP"}).json()
    pid = proj["id"]

    # 1. Site creation + tenant isolation
    site = client.post("/api/v1/sites", headers=h_a, json={"project_id": pid, "code": "S-01", "name": "North Pier"})
    assert site.status_code == 201, site.text
    sid = site.json()["id"]
    assert client.post("/api/v1/sites", headers=h_b, json={"project_id": pid, "code": "S-02", "name": "Hack"}).status_code == 404

    # 2. Tasks + circular dependency check + weighted progress
    t1 = client.post("/api/v1/tasks", headers=h_a, json={"project_id": pid, "site_id": sid, "code": "T-01", "title_en": "Excavation", "planned_quantity": "100", "weight": "1"}).json()
    t2 = client.post("/api/v1/tasks", headers=h_a, json={"project_id": pid, "site_id": sid, "code": "T-02", "title_en": "Piling", "planned_quantity": "50", "weight": "3"}).json()
    assert client.post(f"/api/v1/tasks/{t2['id']}/dependencies", headers=h_a, json={"depends_on_task_id": t1["id"]}).status_code == 201
    # Reverse creates a cycle -> 409
    assert client.post(f"/api/v1/tasks/{t1['id']}/dependencies", headers=h_a, json={"depends_on_task_id": t2["id"]}).status_code == 409

    # Update progress: T1=100% (w=1), T2=50% (w=3) -> weighted = (100+150)/4 = 62.5%
    assert client.patch(f"/api/v1/tasks/{t1['id']}/progress", headers=h_a, json={"completed_quantity": "100", "status": "completed"}).status_code == 200
    assert client.patch(f"/api/v1/tasks/{t2['id']}/progress", headers=h_a, json={"completed_quantity": "25", "status": "in_progress"}).status_code == 200
    prog = client.get(f"/api/v1/projects/{pid}/progress-summary", headers=h_a).json()
    assert Decimal(prog["weighted_progress_percent"]) == Decimal("62.5000")

    # 3. Daily site report lifecycle + idempotency
    dsr = client.post("/api/v1/daily-reports", headers=h_a, json={"project_id": pid, "site_id": sid, "report_date": str(date.today()), "work_performed": "Excavated 100 m3", "idempotency_key": "dsr-1"})
    assert dsr.status_code == 201, dsr.text
    assert client.post("/api/v1/daily-reports", headers=h_a, json={"project_id": pid, "site_id": sid, "report_date": str(date.today()), "work_performed": "Dup", "idempotency_key": "dsr-1"}).status_code == 409
    rid = dsr.json()["id"]
    assert client.post(f"/api/v1/daily-reports/{rid}/submit", headers=h_a).status_code == 200
    assert client.post(f"/api/v1/daily-reports/{rid}/approve", headers=h_a).status_code == 200
    # Re-approving blocked
    assert client.post(f"/api/v1/daily-reports/{rid}/approve", headers=h_a).status_code == 409

    # 4. Worker + attendance duplicate guard
    wrk = client.post("/api/v1/workers", headers=h_a, json={"code": "W-01", "name_en": "Ali Hassan", "trade": "Mason"}).json()
    att = client.post("/api/v1/attendance", headers=h_a, json={"worker_id": wrk["id"], "project_id": pid, "site_id": sid, "work_date": str(date.today()), "status": "present"})
    assert att.status_code == 201, att.text
    assert client.post("/api/v1/attendance", headers=h_a, json={"worker_id": wrk["id"], "project_id": pid, "site_id": sid, "work_date": str(date.today()), "status": "present"}).status_code == 409

    # 5. Equipment + meter validation
    eq = client.post("/api/v1/equipment", headers=h_a, json={"code": "EQ-01", "name": "Excavator CAT", "category": "Heavy"}).json()
    assert client.post("/api/v1/equipment-usage", headers=h_a, json={"equipment_id": eq["id"], "project_id": pid, "usage_date": str(date.today()), "start_meter": "100", "end_meter": "90"}).status_code == 400
    assert client.post("/api/v1/equipment-usage", headers=h_a, json={"equipment_id": eq["id"], "project_id": pid, "usage_date": str(date.today()), "start_meter": "100", "end_meter": "108", "operating_hours": "8"}).status_code == 201

    # 6. Material consumption delegates to Phase 07 inventory issue
    uom = client.post("/api/v1/units-of-measure", headers=h_a, json={"code": "m3", "name_en": "Cubic Meter"}).json()
    mat = client.post("/api/v1/materials", headers=h_a, json={"name_en": "Concrete", "unit_id": uom["id"]}).json()
    wh = client.post("/api/v1/warehouses", headers=h_a, json={"code": "WH-1", "name_en": "Main"}).json()
    client.post("/api/v1/inventory/receipts", headers=h_a, json={"warehouse_id": wh["id"], "material_id": mat["id"], "quantity": "50", "unit_cost": "1000", "currency_code": "EGP", "idempotency_key": "ex-rec-1"})
    # Over-issue blocked by Phase 07 negative-stock guard
    assert client.post("/api/v1/site-materials/issue", headers=h_a, json={"project_id": pid, "site_id": sid, "task_id": t1["id"], "warehouse_id": wh["id"], "material_id": mat["id"], "quantity": "60", "idempotency_key": "ex-iss-bad"}).status_code == 409
    iss = client.post("/api/v1/site-materials/issue", headers=h_a, json={"project_id": pid, "site_id": sid, "task_id": t1["id"], "warehouse_id": wh["id"], "material_id": mat["id"], "quantity": "20", "idempotency_key": "ex-iss-1"})
    assert iss.status_code == 201, iss.text
    bals = client.get(f"/api/v1/inventory/balances?material_id={mat['id']}", headers=h_a).json()
    assert Decimal(bals[0]["quantity"]) == Decimal("30.0000")

    # 7. Quality inspection & defect close requires verified
    insp = client.post("/api/v1/inspections", headers=h_a, json={"project_id": pid, "site_id": sid, "inspection_type": "Rebar", "inspection_date": str(date.today())}).json()
    d = client.post("/api/v1/defects", headers=h_a, json={"inspection_id": insp["id"], "description": "Spacing mismatch", "severity": "high"}).json()
    assert client.patch(f"/api/v1/defects/{d['id']}/status", headers=h_a, json={"status": "closed"}).status_code == 409
    assert client.patch(f"/api/v1/defects/{d['id']}/status", headers=h_a, json={"status": "verified"}).status_code == 200
    assert client.patch(f"/api/v1/defects/{d['id']}/status", headers=h_a, json={"status": "closed"}).status_code == 200

    # 8. HSE & Milestones
    assert client.post("/api/v1/hse-records", headers=h_a, json={"project_id": pid, "record_type": "near_miss", "severity": "medium", "occurred_on": str(date.today()), "description": "Loose scaffold board"}).status_code == 201
    assert client.post("/api/v1/milestones", headers=h_a, json={"project_id": pid, "title": "Foundation Complete", "due_date": str(date.today())}).status_code == 201
