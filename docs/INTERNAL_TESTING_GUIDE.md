# EL FARIDA CONSTRUCTION — Internal Testing Guide

**Project Status:** Active Development (NOT frozen, NOT production-released).

## 1. Installing the Debug APK
- Artifact path: `android/app/build/outputs/apk/debug/app-debug.apk`
- Connect Android device via USB debugging and check: `adb devices -l`
- Forward backend port: `adb reverse tcp:8001 tcp:8001`
- Install APK: `adb install -r android/app/build/outputs/apk/debug/app-debug.apk`

## 2. Inspecting Diagnostics & Collecting Logs
1. Open the app → **Settings** → **Diagnostics & Logs**.
2. Errors persist offline in `AsyncStorage` even when Metro is closed.
3. Tap **Sync** when connected to upload sanitized events to `POST /api/v1/diagnostics/events`.
4. Tap **JSON** or **TXT** to export and share via Android Share Sheet.
5. Backend correlation: `docker logs --tail 200 elfarida_backend | Select-String "<request_id>"`
6. Android Logcat: `adb logcat *:E ReactNativeJS:V`
