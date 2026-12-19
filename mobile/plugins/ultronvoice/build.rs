// Each command is implemented in Kotlin (android/src/main/java/VoicePlugin.kt).
const COMMANDS: &[&str] = &[
    "listen", "speak", "stop", "call", "sms", "whatsapp", "contacts", "set_link", "alerts", "control", "wake",
];

fn main() {
    tauri_plugin::Builder::new(COMMANDS).android_path("android").build();
}
