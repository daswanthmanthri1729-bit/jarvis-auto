//! Ultron for Android: the Ultron screen (the same page as on the PC) plus the phone's
//! own voice, calls, texts, WhatsApp and message alerts (tauri-plugin-ultronvoice).
#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_ultronvoice::init())
        .run(tauri::generate_context!())
        .expect("error while running Ultron");
}
