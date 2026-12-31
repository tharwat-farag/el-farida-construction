# EL FARIDA CONSTRUCTION — Logging & Diagnostics Guide

## 1. Opening the Diagnostics Center (Mobile)
1. Open the app → **Settings** tab → **Diagnostics & Logs** (`التشخيص والسجلات`).
2. Review KPIs (Total, Critical, Errors, Warnings) and last sync timestamp.
3. Tap **Sync** to upload queued local events to `/api/v1/diagnostics/events`.
4. Tap **JSON** or **TXT** to export and share via Android Share Sheet.

## 2. Correlating Mobile & Backend Errors
- Every outgoing mobile API call attaches `X-Request-ID` and `X-Correlation-ID`.
- Backend responses echo both headers and include `error.request_id` on failures.
- Copy the `request_id` from the Diagnostics Center and search:
  - Docker logs: `docker logs elfarida_backend | Select-String "<request_id>"`
  - Database: `SELECT error_id, severity, module, message, occurrence_count FROM diagnostic_events WHERE request_id = '<request_id>';`

## 3. Inspecting Infrastructure Logs
- Backend container: `docker logs --tail 200 elfarida_backend`
- PostgreSQL container: `docker logs --tail 100 elfarida_postgres`
- Android Logcat (when USB connected): `adb logcat *:E ReactNativeJS:V`

## 4. Security & Privacy
- Both mobile and backend automatically redact `Bearer` tokens, `password`, `access_token`, `refresh_token`, `secret_key`, and `authorization` values before storing or exporting diagnostic events.
