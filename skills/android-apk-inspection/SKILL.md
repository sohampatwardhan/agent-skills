---
name: android-apk-inspection
description: "Use this when inspecting or decompiling an Android app from a Play Store link, package name, or APK, split APK, or AAB file to examine its manifest, resources, UI structure, or code."
metadata:
  version: "1.1.0"
---
# Android APK Inspection

Use this workflow for read-only inspection and decompilation of an Android app—from a user-provided `.apk`/split APK/`.aab` file, an `adb pull` from the user's own device, or a Google Play Store link / package name for a free public app—to examine its manifest, resources, UI structure, backend routes, and application code.

## Ground rules

- Accept a user-provided `.apk`, split APK (`.xapk`/`.apkm`/`.apks`), or `.aab` file, an APK pulled from the user's own device via `adb pull`, or a Google Play Store link / package ID for a **free, publicly listed app** (fetched from public APK mirrors such as APKPure or APKMirror, or with `apkeep`).
- Do not bypass Google Play Store protections or DRM, and do not download paid or restricted apps.
- Keep analysis read-only: do not patch, repackage, re-sign, or tamper with APKs, and do not use this workflow to bypass security controls (such as certificate pinning, licensing, or integrity checks) or hunt for exploitable flaws.
- Never print, log, commit, or copy embedded keys, tokens, or secrets into chat, skills, or repositories.

## Steps

1. **Obtain the APK and prepare a workspace**
   - Create a dedicated folder (for example `/workspace/decompiles/<app-name>`) and keep the original `.apk`, `.xapk`, or `.aab` untouched.
   - If given a Play Store URL (`https://play.google.com/store/apps/details?id=<package>`) or package ID for a free app, extract the package ID and download the `.apk` or `.xapk` from a public APK mirror (such as APKPure or APKMirror) or via `apkeep`. Otherwise use the user-provided file or `adb pull` from their device.
   - Check which tools are installed (`unzip`, `apktool`, `jadx`, `aapt2`, `bundletool`, `prettier` or `js-beautify`) and install only what is needed.

2. **Unpack and identify the framework**
   - If given a split-APK archive (`.xapk`, `.apkm`, `.apks`), unzip it to locate `base.apk` and any config/resource splits. If given an `.aab`, inspect or extract APKs with `bundletool`.
   - Run `unzip -l base.apk` to identify the app stack:
     - **Native Java/Kotlin**: `classes*.dex`, `res/layout/`, `res/values/`
     - **React Native**: `assets/index.android.bundle` (check with `file` whether it is plain JavaScript or Hermes bytecode)
     - **Flutter**: `lib/*/libflutter.so`, `lib/*/libapp.so`, `assets/flutter_assets/`
     - **Cordova / Capacitor / WebView**: `assets/www/` or `assets/public/`

3. **Decode the manifest and resources**
   - Run `apktool d base.apk -o apktool` (pass `--no-src` when you only need manifest and resources and plan to use `jadx` for code).
   - Inspect `apktool/AndroidManifest.xml` for the package ID, version, exported activities, deep links, and declared permissions.
   - Inspect `apktool/res/` for strings, colors, themes, styles, fonts, drawables, and XML layouts.

4. **Decompile code and format bundles**
   - **DEX (Java/Kotlin)**: run `jadx -d jadx-out base.apk` (add `--deobf` only if obfuscated identifiers make navigation difficult). Search `jadx-out/sources/` with `rg` for activities, screens, API base URLs, Retrofit/HTTP routes, models, or constants.
   - **React Native**: if `assets/index.android.bundle` is plain minified JavaScript, pretty-print it into a readable file (for example `bundle.pretty.js` using `prettier` or `js-beautify`) so `rg` and line-numbered reads work cleanly. If `file` reports Hermes bytecode, note that it is not plain JS.
   - **WebView / Capacitor**: inspect HTML, CSS, and JS files under `assets/www/` or `assets/public/`, formatting minified bundles as needed.

5. **Summarize the structure**
   - Report the package ID, version, detected framework, main screens or navigation structure, backend API base URLs/routes (when relevant), theme tokens or key assets, and the workspace paths to the decoded files so follow-up work can build on them directly.
