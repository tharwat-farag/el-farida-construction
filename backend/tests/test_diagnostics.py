from fastapi.testclient import TestClient


def _register_company(client: TestClient, email: str, code: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword!123", "full_name": f"Owner {code}"},
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['tokens']['access_token']}"}
    comp = client.post(
        "/api/v1/companies",
        headers=headers,
        json={"code": code, "name_en": f"Company {code}", "base_currency_code": "EGP"},
    )
    assert comp.status_code == 201, comp.text
    return headers


def test_diagnostics_ingest_grouping_redaction_correlation_and_isolation(client: TestClient) -> None:
    h_a = _register_company(client, "diag_a@example.com", "DIAGA")
    h_b = _register_company(client, "diag_b@example.com", "DIAGB")

    # Request correlation header round-trip
    resp = client.get("/api/v1/health", headers={"X-Request-ID": "req-corr-12345"})
    assert resp.headers.get("X-Request-ID") == "req-corr-12345"
    assert resp.headers.get("X-Correlation-ID") == "req-corr-12345"

    # Error payload contains request_id
    err = client.get("/api/v1/customers/00000000-0000-0000-0000-000000000099", headers={**h_a, "X-Request-ID": "req-err-99"})
    assert err.status_code == 404
    assert err.json()["error"]["request_id"] == "req-err-99"

    # Ingest two duplicate events with secret values
    batch = {
        "events": [
            {
                "error_id": "ERR-001",
                "request_id": "req-err-99",
                "severity": "ERROR",
                "source": "mobile",
                "module": "finance",
                "screen": "InvoiceForm",
                "message": "Failed with Bearer eyJhbGciOiJIUzI1NiJ9.secret and password=MySecret123",
                "device_info": {"model": "Android", "access_token": "secret-tok"},
            },
            {
                "error_id": "ERR-002",
                "request_id": "req-err-100",
                "severity": "ERROR",
                "source": "mobile",
                "module": "finance",
                "screen": "InvoiceForm",
                "message": "Failed with Bearer eyJhbGciOiJIUzI1NiJ9.secret and password=MySecret123",
            },
        ]
    }
    ing = client.post("/api/v1/diagnostics/events", headers=h_a, json=batch)
    assert ing.status_code == 201, ing.text
    assert ing.json()["accepted"] == 1
    assert ing.json()["grouped"] == 1

    # Verify redaction & grouping
    events = client.get("/api/v1/diagnostics/events?search=ERR-001", headers=h_a)
    assert events.status_code == 200, events.text
    ev = events.json()[0]
    assert ev["occurrence_count"] == 2
    assert "MySecret123" not in ev["message"]
    assert "[REDACTED]" in ev["message"]
    assert ev["device_info"]["access_token"] == "[REDACTED]"

    # Update status
    upd = client.patch(f"/api/v1/diagnostics/events/{ev['id']}/status", headers=h_a, json={"status": "investigating"})
    assert upd.status_code == 200
    assert upd.json()["status"] == "investigating"

    # Summary
    summ = client.get("/api/v1/diagnostics/summary", headers=h_a)
    assert summ.status_code == 200
    assert summ.json()["error_count"] == 1

    # Cross-tenant isolation: Company B cannot read Company A's events
    assert client.get(f"/api/v1/diagnostics/events/{ev['id']}", headers=h_b).status_code == 404
    assert client.get("/api/v1/diagnostics/events", headers=h_b).json() == []
