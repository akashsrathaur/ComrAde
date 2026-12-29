use std::sync::Mutex;
use tauri::{Emitter, Manager, WindowEvent};
use tauri_plugin_store::StoreExt;
use tauri_plugin_global_shortcut::GlobalShortcutExt;

mod commands;
mod notch;
mod python_backend;
mod settings;

use commands::*;
use python_backend::PythonBackend;
use settings::Settings;

struct AppState {
    python_backend: Mutex<Option<PythonBackend>>,
    settings: Mutex<Settings>,
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() -> Result<(), Box<dyn std::error::Error>> {
    tauri::Builder::default()
        .plugin(tauri_plugin_store::Builder::new().build())
        .plugin(tauri_plugin_global_shortcut::Builder::new()
            .build())
        .manage(AppState {
            python_backend: Mutex::new(None),
            settings: Mutex::new(Settings::default()),
        })
        .setup(|app| {
            app.set_activation_policy(tauri::ActivationPolicy::Accessory);
            let handle = app.handle().clone();
            
            // Load settings from store
            let store = handle.store("settings.json")?;
            if let Some(settings_json) = store.get("settings") {
                if let Ok(settings) = serde_json::from_value::<Settings>(settings_json) {
                    *app.state::<AppState>().settings.lock().unwrap() = settings;
                }
            }

            island(handle.clone(), false)?;
            // Start Python backend
            let settings = app.state::<AppState>().settings.lock().unwrap().clone();
            match PythonBackend::start(&handle, &settings) {
                Ok(backend) => *app.state::<AppState>().python_backend.lock().unwrap() = Some(backend),
                Err(error) => eprintln!("[ComrAde] {error}"),
            }

            let _ = app.global_shortcut().on_shortcut("command+shift+period", |app, _, event| {
                if event.state == tauri_plugin_global_shortcut::ShortcutState::Pressed {
                    let _ = cancel_turn(app.state::<AppState>());
                }
            });
            // Setup global shortcut
            let app_handle = handle.clone();
            let _ = app.global_shortcut().on_shortcut("command+shift+c", move |_app_handle, _shortcut, _| {
                if let Some(window) = app_handle.get_webview_window("main") {
                    let _ = window.emit("reveal_notch", ());
                    let _ = window.unminimize();
                    let _ = window.show();
                    let _ = window.set_focus();
                }
            });

            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                // Hide instead of close
                window.hide().unwrap();
                api.prevent_close();
            }
        })
        .invoke_handler(tauri::generate_handler![
            window_control, creator_link, setup_channel, permissions, island, ui_test_wake, ui_test_failure, ui_test_enabled, ui_test_passed,
            textedit,
            send_message,
            cancel_turn,
            listen_voice,
            confirm_action,
            get_backend_status,
            clear_chat,
            get_settings,
            save_settings,
            clear_memory,
            export_config,
            hide_window,
            show_window,
            toggle_window,
        ])
        .build(tauri::generate_context!())?
        .run(|app, event| {
            if matches!(event, tauri::RunEvent::Exit) {
                // Drop the child before the macOS event loop exits.
                let state = app.state::<AppState>();
                if let Ok(mut backend) = state.python_backend.lock() {
                    drop(backend.take());
                };
            }
        });

    Ok(())
}

fn main() {
    #[cfg(target_os = "macos")]
    if std::env::var_os("COMRADE_BUNDLED").is_none() && std::env::var_os("COMRADE_OLLAMA_HOST").is_none() {
        use std::os::unix::process::CommandExt;
        let exe = std::env::current_exe().unwrap();
        let bundled = exe.parent().unwrap().join("../Resources/bundled.sh");
        if bundled.is_file() {
            // Keep the signed app as the responsible process for macOS privacy prompts.
            // Replacing it with /bin/bash can cause TCC to reject Apple events.
            let status = std::process::Command::new(bundled).status()
                .expect("Cannot start bundled runtime");
            std::process::exit(status.code().unwrap_or(1));
        }
        let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..").canonicalize().unwrap();
        if std::env::current_exe().unwrap().starts_with(root.join(".local/ComrAde.app")) {
            let err = std::process::Command::new(root.join("scripts/local.sh")).exec();
            panic!("Cannot start local runtime: {err}");
        }
    }
    run().expect("error while running tauri application");
}