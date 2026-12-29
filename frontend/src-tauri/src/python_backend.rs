use std::io::{BufRead, BufReader, Write};
use std::path::PathBuf;
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::sync::atomic::{AtomicBool, Ordering};
use tauri::{AppHandle, Emitter, Manager};
use crate::settings::Settings;

pub struct PythonBackend {
    child: Child,
    stdin: ChildStdin,
    status: Arc<Mutex<String>>,
    stopping: Arc<AtomicBool>,
}

impl PythonBackend {
    pub fn start(app: &AppHandle, settings: &Settings) -> Result<Self, String> {
        let backend = Self::backend_path(app)?;
        let python = Self::python_path(&backend)?;
        let workspace = std::env::var_os("COMRADE_WORKSPACE").map(PathBuf::from).unwrap_or_else(|| backend.parent().unwrap_or(&backend).to_path_buf());
        let mut child = Command::new(python)
            .args(["-u", "-m", "comrade", "serve"])
            .current_dir(&backend)
            .envs(settings.to_env_vars())
            .env("COMRADE_WORKSPACE", workspace)
            .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped())
            .spawn().map_err(|e| format!("Cannot start Python: {e}"))?;
        let stdin = child.stdin.take().ok_or("Python stdin unavailable")?;
        let stdout = child.stdout.take().ok_or("Python stdout unavailable")?;
        let stderr = child.stderr.take().ok_or("Python stderr unavailable")?;
        let status = Arc::new(Mutex::new("Starting local backend…".to_string()));
        let state = status.clone();
        let stopping = Arc::new(AtomicBool::new(false));
        let stop_reader = stopping.clone();
        let handle = app.clone();
        std::thread::spawn(move || {
            for line in BufReader::new(stdout).lines().map_while(Result::ok) {
                if stop_reader.load(Ordering::Relaxed) { break; }
                if let Ok(json) = serde_json::from_str::<serde_json::Value>(&line) {
                    if let Some(kind) = json.get("type").and_then(|v| v.as_str()) {
                        if kind == "ready" {
                            *state.lock().unwrap() = format!("Ready · {}", json["model"].as_str().unwrap_or("local model"));
                        } else if kind == "error" {
                            *state.lock().unwrap() = json["message"].as_str().unwrap_or("Backend error").to_string();
                        }
                        // Expose the current mode for local diagnostics, never audio or transcripts.
                        if matches!(kind, "ready" | "wake_armed" | "wake_detected" | "cancelled" | "error") {
                            if let Some(dir) = std::env::var_os("COMRADE_DATA") {
                                let _ = std::fs::write(PathBuf::from(dir).join("voice-state"), kind);
                            }
                        }
                        if kind == "state_changed" {
                            let phase = json["state"].as_str().unwrap_or("");
                            if matches!(phase, "SPEAKING" | "SLEEPING" | "LISTENING") {
                                if let Some(dir) = std::env::var_os("COMRADE_DATA") {
                                    let _ = std::fs::write(PathBuf::from(dir).join("voice-phase"), phase);
                                }
                            }
                        }
                        // A minimized WebKit view may suspend JavaScript and timers.
                        if kind == "wake_detected" {
                            let app = handle.clone();
                            let _ = handle.run_on_main_thread(move || {
                                if let Err(error) = crate::commands::wake_notch(app) {
                                    eprintln!("Notch presentation failed: {error}");
                                }
                            });
                        }
                        let _ = handle.emit(kind, &json);
                    }
                }
            }
            *state.lock().unwrap() = "Python backend disconnected. Check setup and restart.".into();
            if !stop_reader.load(Ordering::Relaxed) { let _ = handle.emit("backend_exit", serde_json::json!({"message": "Python backend disconnected. Check setup and restart."})); }
        });
        std::thread::spawn(move || {
            for line in BufReader::new(stderr).lines().map_while(Result::ok) {
                eprintln!("[ComrAde] {line}");
            }
        });
        Ok(Self { child, stdin, status, stopping })
    }

    pub fn send(&mut self, value: serde_json::Value) -> Result<(), String> {
        if self.child.try_wait().map_err(|e| e.to_string())?.is_some() {
            return Err("Python backend has exited. Restart it in Settings.".into());
        }
        writeln!(self.stdin, "{}", value).map_err(|e| e.to_string())?;
        self.stdin.flush().map_err(|e| e.to_string())
    }

    pub fn status(&self) -> String {
        self.status.lock().unwrap().clone()
    }

    fn backend_path(app: &AppHandle) -> Result<PathBuf, String> {
        let mut candidates = Vec::new();
        if let Some(path) = std::env::var_os("COMRADE_BACKEND") { candidates.push(PathBuf::from(path)); }
        candidates.push(PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../backend"));
        if let Ok(path) = app.path().resource_dir() { candidates.push(path.join("backend")); }
        if let Some(path) = dirs::data_dir() { candidates.push(path.join("ComrAde/backend")); }
        candidates.into_iter().find(|p| p.join("comrade/__main__.py").is_file())
            .ok_or("Backend folder not found. Set COMRADE_BACKEND to the backend directory.".into())
    }

    fn python_path(backend: &PathBuf) -> Result<PathBuf, String> {
        let mut candidates = Vec::new();
        if let Some(path) = std::env::var_os("COMRADE_PYTHON") { candidates.push(PathBuf::from(path)); }
        candidates.push(backend.join(".venv/bin/python"));
        candidates.push(PathBuf::from("/opt/homebrew/bin/python3"));
        candidates.push(PathBuf::from("python3"));
        candidates.into_iter().find(|path| {
            Command::new(path).current_dir(backend)
                .args(["-c", "import sys; assert sys.version_info >= (3, 11); import click, rich, tomlkit"])
                .output().map(|r| r.status.success()).unwrap_or(false)
        }).ok_or("Install Python 3.11+ and backend dependencies, or run scripts/setup.sh.".into())
    }
}

impl Drop for PythonBackend {
    fn drop(&mut self) {
        self.stopping.store(true, Ordering::Relaxed);
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}
