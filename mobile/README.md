# Ultron for Android

The phone app: the same Ultron screen as on the PC, plus the phone's own voice, calls,
texts, WhatsApp and new-message alerts (`plugins/ultronvoice`, Kotlin).

GitHub Actions builds it (`.github/workflows/ultron-release.yml`). To build it yourself you
need the Android SDK and NDK, Java 17 and Rust, then from this folder:

```bash
npm --prefix ../frontend ci
npx --prefix ../frontend tauri android init --ci
npx --prefix ../frontend tauri android build --apk --debug
```
