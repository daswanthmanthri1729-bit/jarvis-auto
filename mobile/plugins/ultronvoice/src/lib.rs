//! Ultron's Android bridge. The commands live in Kotlin (VoicePlugin.kt); each Rust
//! command only hands its arguments to it and returns its answer to the page.
use serde_json::{json, Value};
use tauri::{
    plugin::{Builder, PluginHandle, TauriPlugin},
    AppHandle, Manager, Runtime,
};

struct Native<R: Runtime>(PluginHandle<R>);

async fn native<R: Runtime>(app: &AppHandle<R>, cmd: &str, args: Value) -> Result<Value, String> {
    app.state::<Native<R>>()
        .0
        .run_mobile_plugin_async(cmd, args)
        .await
        .map_err(|e| e.to_string())
}

#[tauri::command]
async fn listen<R: Runtime>(app: AppHandle<R>, lang: String) -> Result<Value, String> {
    native(&app, "listen", json!({ "lang": lang })).await
}
#[tauri::command]
async fn speak<R: Runtime>(app: AppHandle<R>, text: String, lang: String) -> Result<Value, String> {
    native(&app, "speak", json!({ "text": text, "lang": lang })).await
}
#[tauri::command]
async fn stop<R: Runtime>(app: AppHandle<R>) -> Result<Value, String> {
    native(&app, "stop", json!({})).await
}
#[tauri::command]
async fn call<R: Runtime>(app: AppHandle<R>, number: String) -> Result<Value, String> {
    native(&app, "call", json!({ "number": number })).await
}
#[tauri::command]
async fn sms<R: Runtime>(app: AppHandle<R>, number: String, message: String) -> Result<Value, String> {
    native(&app, "sms", json!({ "number": number, "message": message })).await
}
#[tauri::command]
async fn whatsapp<R: Runtime>(app: AppHandle<R>, number: String, message: String) -> Result<Value, String> {
    native(&app, "whatsapp", json!({ "number": number, "message": message })).await
}
#[tauri::command]
async fn contacts<R: Runtime>(app: AppHandle<R>) -> Result<Value, String> {
    native(&app, "contacts", json!({})).await
}
#[tauri::command]
async fn set_link<R: Runtime>(app: AppHandle<R>, address: String, key: String) -> Result<Value, String> {
    native(&app, "setLink", json!({ "address": address, "key": key })).await
}
#[tauri::command]
async fn alerts<R: Runtime>(app: AppHandle<R>, open: bool) -> Result<Value, String> {
    native(&app, "alerts", json!({ "open": open })).await
}

/// Phone control: op is screen, tap, type, scroll, press, open, status or settings.
#[tauri::command]
async fn control<R: Runtime>(app: AppHandle<R>, op: String, n: Option<i64>, text: Option<String>) -> Result<Value, String> {
    native(&app, "control", json!({ "op": op, "n": n.unwrap_or(0), "text": text.unwrap_or_default() })).await
}

/// Always listen: op is start, stop, status, or take (the command heard while closed).
#[tauri::command]
async fn wake<R: Runtime>(app: AppHandle<R>, op: String, name: Option<String>, lang: Option<String>) -> Result<Value, String> {
    native(&app, "wake", json!({ "op": op, "name": name.unwrap_or_default(), "lang": lang.unwrap_or_default() })).await
}

pub fn init<R: Runtime>() -> TauriPlugin<R> {
    Builder::new("ultronvoice")
        .invoke_handler(tauri::generate_handler![
            listen, speak, stop, call, sms, whatsapp, contacts, set_link, alerts, control, wake
        ])
        .setup(|app, api| {
            #[cfg(target_os = "android")]
            {
                let handle = api.register_android_plugin("com.ultron.voice", "VoicePlugin")?;
                app.manage(Native(handle));
            }
            #[cfg(not(target_os = "android"))]
            let _ = (app, api);
            Ok(())
        })
        .build()
}
