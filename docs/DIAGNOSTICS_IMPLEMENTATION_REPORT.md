# EL FARIDA CONSTRUCTION — Diagnostics Implementation Report (Stage 1)

**Date:** 2026-12-25 · **Migration:** `0012_diagnostics_events` (`down_revision = "0011_finance_accounting"`)

## 1. Backend Implementation
- **Model:** `backend/app/models/diagnostics.py` (`diagnostic_events` table, registered in `app/models/__init__.py`).
- **Migration:** `backend/alembic/versions/0012_diagnostics_events.py` (explicit, idempotent DDL with full `downgrade()`).
- **Request Correlation Middleware:** `backend/app/core/middleware.py` assigns/propagates `X-Request-ID` & `X-Correlation-ID`, logs safe JSON metadata, flags slow requests (`>= 1000ms`), never logs request bodies or secrets.
- **Error Envelope:** `backend/app/core/errors.py` includes `request_id` in all error JSON responses.
- **RBAC:** Added `diagnostics.read` and `diagnostics.manage` to `owner` and `admin` roles; any authenticated member of the active company may upload sanitized events via `POST /api/v1/diagnostics/events`.
- **API Routes (`backend/app/api/v1/endpoints/diagnostics.py`):**
  - `POST /api/v1/diagnostics/events` (batch ingest with secret redaction + fingerprint duplicate grouping)
  - `GET /api/v1/diagnostics/summary`
  - `GET /api/v1/diagnostics/events` (filters: `severity`, `module`, `status`, `search`, `limit`, `offset`)
  - `GET /api/v1/diagnostics/events/{event_id}`
  - `PATCH /api/v1/diagnostics/events/{event_id}/status`
- **Tests:** `backend/tests/test_diagnostics.py` covers correlation headers, `request_id` in error payloads, secret redaction, duplicate grouping, status updates, summary, and tenant isolation.

## 2. Mobile Implementation
- **Diagnostics Service:** `src/services/diagnostics/diagnosticsService.ts` — global JS error handler (`ErrorUtils`), secret redaction, fingerprint duplicate grouping with occurrence count, persistent offline storage (`AsyncStorage`, capped at 250 events), bounded sync queue (`MAX_RETRIES = 3`, no infinite loops), JSON/TXT export formatters.
- **Error Boundary:** `src/components/common/ErrorBoundary.tsx` wraps `<RootNavigator />` in `App.tsx`, capturing React render crashes as `CRITICAL` diagnostic events.
- **API Interception:** `src/services/api/apiClient.ts` attaches `X-Request-ID` / `X-Correlation-ID` on every request and captures API errors locally (skipping `/diagnostics/*` to avoid loops).
- **Diagnostics Center UI:** `src/features/settings/screens/DiagnosticsScreen.tsx` (linked from `SettingsScreen.tsx`) — Overview KPIs, severity filter chips, search by error/request ID, details modal with stack trace, retry sync, clear local logs, and Share JSON/TXT export.
- **Localization:** Added EN/AR `diagnostics.*` keys.
- **Tests:** `__tests__/diagnostics.test.ts`.

## 3. Standalone APK Verification Status
- Standalone APK testing without Metro is **pending physical device connection** (`adb devices -l` returned empty). Local AsyncStorage persistence, global handlers, and ErrorBoundary do **not** depend on Metro or dev mode.
