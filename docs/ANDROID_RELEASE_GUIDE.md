# EL FARIDA CONSTRUCTION — Android Release Guide

## 1. Current Build Configuration (`android/app/build.gradle`)

- **Application ID / Namespace:** `com.elfaridaconstruction`
- **Version:** `versionCode 1` / `versionName "1.0"`
- **JS Engine:** Hermes enabled
- **Signing (Current):** `release` currently falls back to `signingConfigs.debug` for local build verification.

## 2. Required Pre-Distribution Steps

1. Generate a private upload keystore (do **not** commit it or passwords to Git):
   ```bash
   keytool -genkeypair -v -storetype PKCS12 -keystore elfarida-release.keystore -alias elfarida-key -keyalg RSA -keysize 2048 -validity 10000
   ```
2. Configure `signingConfigs.release` reading credentials from environment variables or `~/.gradle/gradle.properties`.
3. Set the production HTTPS backend URL in `src/services/api/apiConfig.ts` (never ship `http://127.0.0.1:8001` in release).
4. Review `enableProguardInReleaseBuilds = true` and test all native modules (AsyncStorage, Keychain, Screens, Vector Icons).

## 3. Build Commands (Windows PowerShell)

- Debug APK: `.\android\gradlew.bat -p android assembleDebug --no-daemon`
- Release APK: `.\android\gradlew.bat -p android assembleRelease --no-daemon`
- Output APK: `android\app\build\outputs\apk\release\app-release.apk`
- Signed Play Store AAB (only after configuring release keystore): `.\android\gradlew.bat -p android bundleRelease --no-daemon`
