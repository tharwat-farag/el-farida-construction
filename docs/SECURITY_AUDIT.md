# EL FARIDA CONSTRUCTION — Security Audit

**Date:** 2026-12-25 · **Scope:** Defensive code, configuration, auth, RBAC, tenant isolation, and financial integrity review.

## 1. Controls Confirmed

- **Authentication & Sessions:** Argon2/secure password hashing, short-lived JWT access tokens, rotating hashed refresh tokens with reuse detection, single-use hashed password reset tokens, account lockout thresholds, logout revocation.
- **Mobile Token Storage:** Access & refresh tokens stored in `react-native-keychain` (never in AsyncStorage).
- **Production `SECRET_KEY` Validation:** `backend/app/core/config.py` rejects empty, placeholder, or `< 32`-character secrets in `staging` and `production`.
- **CORS:** Fails closed (`cors_origins` defaults to empty `""`).
- **RBAC & Active Company Context:** Every protected endpoint validates JWT identity, active company membership, and granular permission code server-side.
- **Tenant Isolation:** Composite foreign keys on PostgreSQL + query-level `company_id` filtering verified across domains by `backend/tests/test_security_tenant_isolation.py`.
- **Financial Integrity:** `Decimal` / `NUMERIC(18,4)` monetary columns, `NUMERIC(18,6)` FX rates, balanced double-entry check constraints, closed-period posting guards, immutable posted journals with separate reversal entries, `FOR UPDATE` row locking on allocations/auto-posting, and idempotency keys.
- **Audit Logging:** Append-only `audit_logs` with automatic redaction of sensitive fields (`password`, `token`, `secret_key`, etc.).

## 2. Findings

| Severity | Finding | Remediation |
| --- | --- | --- |
| High | Android `release` build uses `signingConfigs.debug` | Configure private release keystore via Gradle properties / CI secrets (never commit keystores). |
| High | Production mobile `API_BASE_URL` is blank outside `__DEV__` | Inject production HTTPS URL before building a distributable APK/AAB. |
| Medium | Auth rate limiting is in-memory per worker process | Replace with shared Redis store before scaling horizontally beyond one worker. |
| Medium | ProGuard/R8 minification disabled in Android release build | Evaluate enabling `enableProguardInReleaseBuilds = true` with tested keep rules. |
| Low | `httpx` deprecation warning in pytest TestClient | Migrate to `httpx2` when convenient. |
