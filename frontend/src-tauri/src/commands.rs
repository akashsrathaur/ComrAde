use tauri::{AppHandle, Manager, State};
use tauri_plugin_store::StoreExt;
use crate::{AppState, python_backend::PythonBackend, settings::Settings};

fn send(state: &AppState, payload: serde_json::Value) -> Result<(), String> {
    state.python_backend.lock().map_err(|e| e.to_string())?.as_mut()
        .ok_or("Backend not running. Complete setup and save Settings to retry.")?.send(payload)
}

#[tauri::command]
pub fn cancel_turn(state: State<'_, AppState>) -> Result<(), String> {
    send(&state, serde_json::json!({"type": "cancel"}))
}
#[tauri::command]
pub fn textedit(mode: String, content: String, state: State<'_, AppState>) -> Result<(), String> {
    send(&state, serde_json::json!({"type":"textedit","mode":mode,"content":content}))
}
#[tauri::command]
pub fn send_message(content: String, state: State<'_, AppState>) -> Result<(), String> {
    send(&state, serde_json::json!({"type": "message", "content": content}))
}
#[tauri::command]
pub fn listen_voice(wake: bool, state: State<'_, AppState>) -> Result<(), String> {
    send(&state, serde_json::json!({"type": "listen", "wake": wake, "continuous": wake}))
}
#[tauri::command]
pub fn confirm_action(id: String, approved: bool, state: State<'_, AppState>) -> Result<(), String> {
    send(&state, serde_json::json!({"type": "confirmation_response", "id": id, "approved": approved}))
}
#[tauri::command]
pub fn clear_chat(state: State<'_, AppState>) -> Result<(), String> {
    send(&state, serde_json::json!({"type": "clear_chat"}))
}
#[tauri::command]
pub fn get_backend_status(state: State<'_, AppState>) -> String {
    state.python_backend.lock().unwrap().as_ref().map(|b| b.status())
        .unwrap_or_else(|| "Backend not running. Open Settings to retry after setup.".into())
}
#[tauri::command]
pub fn get_settings(state: State<'_, AppState>) -> Settings {
    state.settings.lock().unwrap().clone()
}
#[tauri::command]
pub fn save_settings(settings: Settings, state: State<'_, AppState>, app: AppHandle) -> Result<(), String> {
    let store = app.store("settings.json").map_err(|e| e.to_string())?;
    store.set("settings", serde_json::to_value(&settings).map_err(|e| e.to_string())?);
    store.save().map_err(|e| e.to_string())?;
    *state.settings.lock().unwrap() = settings.clone();
    let mut backend = state.python_backend.lock().unwrap();
    backend.take();
    *backend = Some(PythonBackend::start(&app, &settings)?);
    Ok(())
}
#[tauri::command]
pub fn clear_memory(state: State<'_, AppState>) -> Result<(), String> {
    send(&state, serde_json::json!({"type": "clear_memory", "confirmed": true}))
}
#[tauri::command]
pub fn export_config(state: State<'_, AppState>) -> Settings {
    state.settings.lock().unwrap().clone()
}
#[tauri::command]
pub fn hide_window(app: AppHandle) -> Result<(), String> {
    if let Some(window) = app.get_webview_window("main") { window.hide().map_err(|e| e.to_string())?; }
    Ok(())
}
#[tauri::command]
pub fn show_window(app: AppHandle) -> Result<(), String> {
    app.show().map_err(|e|e.to_string())?;
    if let Some(window) = app.get_webview_window("main") {
        window.show().map_err(|e| e.to_string())?;
        window.set_focus().map_err(|e| e.to_string())?;
    }
    Ok(())
}
#[tauri::command]
pub fn toggle_window(app: AppHandle) -> Result<(), String> {
    if let Some(window) = app.get_webview_window("main") {
        if window.is_visible().unwrap_or(false) { window.hide().map_err(|e| e.to_string())?; }
        else { window.show().map_err(|e| e.to_string())?; window.set_focus().map_err(|e| e.to_string())?; }
    }
    Ok(())
}

#[tauri::command]
pub fn ui_test_enabled() -> bool {
    std::env::var("COMRADE_UI_TEST").as_deref() == Ok("1")
}
#[tauri::command]
pub fn ui_test_passed(app: AppHandle) {
    if ui_test_enabled() {
        eprintln!("ComrAde UI smoke passed");
        app.exit(0);
    }
}

#[tauri::command]
pub fn island(app: AppHandle, compact: bool) -> Result<(), String> {
    let w = app.get_webview_window("main").ok_or("Missing window")?;
    use objc2::MainThreadMarker;
    use objc2_app_kit::{NSScreen, NSWindow};
    let mtm = MainThreadMarker::new().ok_or("Window placement requires the main thread")?;
    let screens = NSScreen::screens(mtm);
    let screen = screens.iter().find(|s| s.safeAreaInsets().top > 0.)
        .or_else(|| screens.firstObject()).ok_or("Missing display")?;
    let frame = screen.frame();
    let inset = screen.safeAreaInsets().top;
    let mut target = frame;
    target.size.width = if compact { 234. } else { 400. };
    target.size.height = if compact { 88. + inset } else { 600. };
    target.origin.x += ((frame.size.width - target.size.width) / 2.).round();
    target.origin.y += frame.size.height - target.size.height - if compact { 0. } else { inset };
    // Tauri owns this NSWindow for the lifetime of the webview.
    let native = unsafe { &*(w.ns_window().map_err(|e| e.to_string())? as *const NSWindow) };
    w.set_resizable(!compact).map_err(|e| e.to_string())?;
    *ZOOM_FRAME.lock().unwrap() = None;
    use objc2_app_kit::NSWindowCollectionBehavior as Behavior;
    native.setCollectionBehavior(Behavior::CanJoinAllSpaces
        | Behavior::FullScreenAuxiliary
        | Behavior::CanJoinAllApplications
        | Behavior::Stationary);
    native.setHidesOnDeactivate(false);
    native.setLevel(if compact { 26 } else { 3 });
    native.setHasShadow(!compact);
    native.setFrame_display(target, true);
    crate::notch::track(w.clone(), compact);
    if compact { return Ok(()); }
    w.unminimize().map_err(|e| e.to_string())?;
    w.show().map_err(|e| e.to_string())
}

#[tauri::command]
pub async fn permissions(action: String) -> Result<serde_json::Value, String> {
    if !matches!(action.as_str(), "status" | "mic" | "screen" | "access") {
        return Err("Unknown permission".into());
    }
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    let helper = exe.parent().unwrap().join("../Resources/permissions");
    if !helper.is_file() { return Ok(serde_json::Value::Null); }
    if action != "status" {
        std::process::Command::new(&helper).arg(action).spawn().map_err(|e|e.to_string())?;
    }
    let output = std::process::Command::new(helper).arg("status").output().map_err(|e|e.to_string())?;
    let mut status: serde_json::Value = serde_json::from_slice(&output.stdout).map_err(|e|e.to_string())?;
    if let Some(dir) = std::env::var_os("COMRADE_DATA") {
        let _ = std::fs::write(std::path::PathBuf::from(dir).join("setup-permissions.json"), status.to_string());
    }
    status["connectApps"] = serde_json::json!(std::env::var("COMRADE_CONNECT").as_deref()==Ok("1"));
    status["enableWake"] = serde_json::json!(std::env::var("COMRADE_ENABLE_WAKE").as_deref()==Ok("1"));
    Ok(status)
}

#[tauri::command]
pub fn window_control(app: AppHandle, action: String) -> Result<(), String> {
    let window = app.get_webview_window("main").ok_or("Missing window")?;
    match action.as_str() {
        "minimize" => window.minimize(),
        "zoom" => {
            use objc2_app_kit::NSWindow;
            let _main = objc2::MainThreadMarker::new().ok_or("Zoom requires main thread")?;
            let native = unsafe { &*(window.ns_window().map_err(|e|e.to_string())? as *const NSWindow) };
            let mut frame = native.frame();
            let mut saved = ZOOM_FRAME.lock().unwrap();
            if let Some((x,y,width,height)) = saved.take() {
                frame.origin.x=x;
                frame.origin.y=y;
                frame.size.width=width;
                frame.size.height=height;
            } else {
                let screen = native.screen().ok_or("Missing display")?;
                *saved = Some((frame.origin.x,frame.origin.y,frame.size.width,frame.size.height));
                frame = screen.visibleFrame();
            }
            drop(saved);
            native.setFrame_display(frame,true);
            return Ok(());
        },
        _ => return Err("Unknown window action".into()),
    }.map_err(|e| e.to_string())
}

#[tauri::command]
pub fn creator_link(site: String) -> Result<(), String> {
    let url = match site.as_str() {
        "Instagram" => "https://www.instagram.com/akashsrathaur/",
        "LinkedIn" => "https://www.linkedin.com/in/akashsrathaur/",
        "GitHub" => "https://github.com/akashsrathaur",
        "X" => "https://x.com/akashsrathaur",
        _ => return Err("Unknown profile".into()),
    };
    std::process::Command::new("/usr/bin/open")
        .arg(url)
        .status().map_err(|e| e.to_string())?
        .success().then_some(()).ok_or("Unable to open profile".into())
}

#[tauri::command]
pub fn ui_test_failure(app: AppHandle, reason: String) {
    if ui_test_enabled() {
        eprintln!("UI smoke failed: {reason}");
        app.exit(1);
    }
}

static ZOOM_FRAME: std::sync::Mutex<Option<(f64,f64,f64,f64)>> = std::sync::Mutex::new(None);

/// Present voice wake without activating the app or taking keyboard focus.
pub fn wake_notch(app: AppHandle) -> Result<(), String> {
    island(app.clone(), true)?;
    let w = app.get_webview_window("main").ok_or("Missing window")?;
    let native = unsafe { &*(w.ns_window().map_err(|e|e.to_string())?
        as *const objc2_app_kit::NSWindow) };
    if native.isMiniaturized() { native.deminiaturize(None); }
    native.orderFrontRegardless();
    Ok(())
}

#[tauri::command]
pub fn ui_test_wake(app: AppHandle) -> Result<(), String> {
    use tauri::Emitter;
    if !ui_test_enabled() { return Err("Test mode required".into()); }
    wake_notch(app.clone())?;
    app.emit("wake_detected", ()).map_err(|e|e.to_string())
}

#[tauri::command]
pub async fn setup_channel(channel: String) -> Result<serde_json::Value, String> {
    let exe = std::env::current_exe().map_err(|e| e.to_string())?;
    let bin = exe.parent().ok_or("No app bundle")?.join("../Resources/.local/bin");
    let mut cmd = match channel.as_str() {
        "mail" => {
            let mut c = tokio::process::Command::new("/usr/bin/osascript");
            c.arg("-l").arg("JavaScript").arg(bin.join("Mail.js")).arg("setup");
            c
        },
        "controls" => {
            let mut c = tokio::process::Command::new(bin.join("desktop"));
            c.arg("test");
            c
        },
        "contacts" | "status" | "openWhatsApp" => {
            let mut c = tokio::process::Command::new(bin.join("communications"));
            c.arg(&channel);
            c
        },
        _ => return Err("Unsupported setup channel".into()),
    };
    let out = tokio::time::timeout(std::time::Duration::from_secs(90), cmd.kill_on_drop(true).output())
        .await.map_err(|_| "Setup timed out. Try again.")?.map_err(|e| e.to_string())?;
    let data: serde_json::Value = serde_json::from_slice(&out.stdout)
        .map_err(|_| "Check the installed ComrAde app and macOS permissions.".to_string())?;
    if let Some(dir) = std::env::var_os("COMRADE_DATA") {
        // Only setup flags are stored. Never store address books or inbox data.
        let _ = std::fs::write(std::path::PathBuf::from(dir).join(format!("setup-{channel}.json")), data.to_string());
    }
    Ok(data)
}
