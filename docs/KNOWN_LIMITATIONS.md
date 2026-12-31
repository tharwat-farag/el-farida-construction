# EL FARIDA CONSTRUCTION — Known Limitations

1. **Physical Android E2E (Phase 12):** No ADB device was connected (`adb devices -l` empty); Phases 05–12 device walkthroughs remain to be executed manually on hardware.
2. **Release Signing & Prod URL:** `android/app/build.gradle` uses the debug keystore for `release` builds and `apiConfig.ts` leaves the non-`__DEV__` URL blank until a production HTTPS domain and keystore are supplied.
3. **Arabic PDF Export (Phases 06 & 08):** `GET /estimates/{id}/pdf?lang=ar` and quotation Arabic PDF return `501 Not Implemented` pending bundled Arabic TTF fonts and RTL reshaping.
4. **In-Memory Auth Rate Limiter:** Single-process only; swap to Redis before multi-worker horizontal scaling.
5. **ProGuard / R8:** Currently disabled (`enableProguardInReleaseBuilds = false`).
6. **Follow-Up Mobile Screens:** Full create/edit forms for Real Estate Buildings/Floors, standalone Finance payment-allocation screens, and standalone document detail screens can be expanded on top of the existing live backend APIs.
7. **Non-Blocking Tooling Warnings:** Docker classic builder fallback (`buildx` absent), pytest `StarletteDeprecationWarning`, and Gradle AGP 9 legacy variant API warnings.
