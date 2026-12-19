# Ultron for Android

The phone app: the same Ultron screen as on the PC, plus the phone's own voice, calls,
texts, WhatsApp, new-message alerts and phone control (`plugins/ultronvoice`, Kotlin).

**Phone control.** In the app: Settings > Phone > *Phone control*, then turn on “Ultron phone control”
in Accessibility. Now say *“open YouTube and search lo-fi music”* or *“turn on dark mode”*.
Ultron reads the screen, then opens apps, taps, types, scrolls and presses Back / Home, one step
at a time (at most 15 steps). It asks your yes before tapping anything that sounds like send, pay,
buy, order or delete, and it never types into password fields. Its brain is your PC's when
linked, otherwise your cloud key.

GitHub Actions builds it (`.github/workflows/ultron-release.yml`). To build it yourself you
need the Android SDK and NDK, Java 17 and Rust, then from this folder:

```bash
npm --prefix ../frontend ci
npx --prefix ../frontend tauri android init --ci
npx --prefix ../frontend tauri android build --apk --debug
```
