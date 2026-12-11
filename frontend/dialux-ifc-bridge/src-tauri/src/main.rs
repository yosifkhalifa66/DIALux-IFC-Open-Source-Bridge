use std::path::PathBuf;
use std::sync::Arc;
use tokio::sync::Mutex;
use tauri::{
    command, generate_context, generate_handler, AppHandle, Manager, Runtime, State,
    WindowEvent, Emitter, Listener,
};
use serde::{Deserialize, Serialize};
use std::process::{Command, Stdio};
use std::sync::OnceLock;
use tokio::process::Command as TokioCommand;
use tokio::io::{AsyncBufReadExt, BufReader};
use std::process::Stdio as StdStdio;
use tauri::plugin::{Builder, Plugin};
use tauri_plugin_dialog::DialogExt;
use tauri_plugin_fs::FsExt;
use tauri_plugin_shell::ShellExt;
use tauri_plugin_opener::OpenerExt;
use tauri_plugin_clipboard_manager::ClipboardManagerExt;
use tauri_plugin_dialog::DialogExt;
use tauri_plugin_http::HttpExt;
use tauri_plugin_clipboard_manager::ClipboardManagerExt;

// ============================================================================
// Types
// ============================================================================

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct FileInfo {
    path: String,
    name: String,
    size: u64,
    extension: String,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct IFCSummary {
    project_name: String,
    authoring_app: String,
    schema: String,
    detected_unit: String,
    unit_scale_to_meters: f64,
    total_elements: usize,
    rooms: usize,
    storeys: usize,
    category_counts: std::collections::HashMap<String, usize>,
    storeys: Vec<StoreyInfo>,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct StoreyInfo {
    name: String,
    elevation: f64,
    elevation_defined: bool,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct ProcessingStage {
    id: String,
    label: String,
    status: String, // "pending", "current", "completed", "error"
    progress: Option<f32>,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct ProcessingResult {
    success: bool,
    output_path: Option<String>,
    error: Option<String>,
    warnings: Vec<String>,
    native_result: Option<serde_json::Value>,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct ProcessingStages {
    stages: Vec<ProcessingStage>,
    current_stage: String,
    progress: f32,
    current_operation: String,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct EnvironmentStatus {
    dialux_available: bool,
    dialux_path: Option<String>,
    dialux_version: Option<String>,
    python_available: bool,
    python_version: Option<String>,
    ifcopenshell_available: bool,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct DIALuxStatus {
    connected: bool,
    running: bool,
    installed: bool,
    install_path: Option<String>,
    version: Option<String>,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct ExportOptions {
    file_path: String,
    output_dir: String,
    categories: Vec<String>,
    storeys: Vec<String>,
    output_unit: String,
    grouping: String,
    include_spaces: bool,
    include_curtain_walls: bool,
    include_native_geometry: bool,
    preserve_names: bool,
    rebase_origin: bool,
    room_defaults: std::collections::HashMap<String, f64>,
}

#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct CADImportOptions {
    source_unit: String,
    room_height_m: f64,
    workplane_m: f64,
    minimum_room_area_m2: f64,
    layer_profile: String,
    override_unit: Option<String>,
    use_improved_detector: bool,
}

// ============================================================================
// Python Backend Manager
// ============================================================================

struct PythonBackend {
    process: Arc<Mutex<Option<tokio::process::Child>>>,
    port: u16,
    base_url: String,
}

impl PythonBackend {
    fn new() -> Self {
        Self {
            process: Arc::new(Mutex::new(None)),
            port: 8765,
            base_url: "http://localhost:8765".to_string(),
        }
    }

    async fn start(&self, python_path: Option<String>, script_path: PathBuf) -> Result<(), String> {
        let mut process_guard = self.process.lock().await;
        
        if process_guard.is_some() {
            return Ok(()); // Already running
        }

        let python = python_path.unwrap_or_else(|| "python".to_string());
        
        let mut cmd = TokioCommand::new(&python);
        cmd.arg(script_path)
            .arg("--port")
            .arg("8765")
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .stdin(Stdio::null());

        #[cfg(windows)]
        {
            cmd.creation_flags(0x08000000); // CREATE_NO_WINDOW
        }

        let mut child = cmd.spawn()
            .map_err(|e| format!("Failed to start Python backend: {}", e))?;

        // Wait a moment for server to start
        tokio::time::sleep(tokio::time::Duration::from_secs(2)).await;

        // Check if process is still alive
        if let Some(exit_status) = child.try_wait().map_err(|e| format!("Failed to check process: {}", e))? {
            return Err(format!("Python backend exited with status: {:?}", exit_status));
        }

        *process_guard = Some(child);
        Ok(())
    }

    async fn stop(&self) {
        let mut process_guard = self.process.lock().await;
        if let Some(mut child) = process_guard.take() {
            let _ = child.kill().await;
        }
    }

    fn base_url(&self) -> &str {
        &self.base_url
    }

    async fn is_running(&self) -> bool {
        let process_guard = self.process.lock().await;
        if let Some(child) = process_guard.as_ref() {
            child.try_wait().ok().flatten().is_none()
        } else {
            false
        }
    }
}

// ============================================================================
// Application State
// ============================================================================

struct AppState {
    python_backend: PythonBackend,
    python_script_path: PathBuf,
    python_path: Option<String>,
}

// ============================================================================
// Commands
// ============================================================================

#[command]
async fn check_environment(state: State<'_, AppState>) -> Result<EnvironmentStatus, String> {
    // Check DIALux
    let dialux_path = find_dialux_installation();
    let dialux_available = dialux_path.is_some();
    
    // Check Python
    let python_output = Command::new("python")
        .arg("--version")
        .output()
        .ok();
    let python_available = python_output.as_ref().map(|o| o.status.success()).unwrap_or(false);
    let python_version = python_output
        .and_then(|o| String::from_utf8(o.stdout).ok())
        .map(|v| v.trim().to_string());

    // Check IfcOpenShell
    let ifcopenshell_available = Command::new("python")
        .arg("-c")
        .arg("import ifcopenshell")
        .output()
        .map(|o| o.status.success())
        .unwrap_or(false);

    // Get DIALux version if available
    let dialux_version = if let Some(path) = &dialux_path {
        get_dialux_version(path).await.ok()
    } else {
        None
    };

    Ok(EnvironmentStatus {
        dialux_available,
        dialux_path,
        dialux_version,
        python_available,
        python_version,
        ifcopenshell_available,
    })
}

#[command]
async fn start_python_backend(state: State<'_, AppState>) -> Result<bool, String> {
    let state = state.inner();
    let script_path = state.python_script_path.clone();
    
    state.python_backend.start(state.python_path.clone(), script_path).await?;
    Ok(true)
}

#[command]
async fn load_ifc(state: State<'_, AppState>, file_path: String) -> Result<IFCSummary, String> {
    // Call Python backend
    let client = reqwest::Client::new();
    let response = reqwest::Client::new()
        .post("http://localhost:8765/api/ifc/load")
        .json(&serde_json::json!({ "file_path": file_path }))
        .send()
        .await
        .map_err(|e| format!("Failed to connect to backend: {}", e))?;
    
    if !response.status().is_success() {
        let error = response.json::<serde_json::Value>().await
            .map(|v| v["message"].as_str().unwrap_or("Unknown error").to_string())
            .unwrap_or_else(|_| "Failed to load IFC".to_string());
        return Err(error);
    }
    
    response.json().await.map_err(|e| format!("Failed to parse response: {}", e))
}

#[command]
async fn load_cad(state: State<'_, AppState>, file_path: String, options: CADImportOptions) -> Result<serde_json::Value, String> {
    let client = reqwest::Client::new();
    let response = client
        .post("http://localhost:8765/api/cad/load")
        .json(&serde_json::json!({
            "file_path": file_path,
            "options": options
        }))
        .send()
        .await
        .map_err(|e| format!("Failed to connect to backend: {}", e))?;
    
    if !response.status().is_success() {
        let error = response.json::<serde_json::Value>().await
            .map(|v| v["message"].as_str().unwrap_or("Unknown error").to_string())
            .unwrap_or_else(|_| "Failed to load CAD".to_string());
        return Err(error);
    }
    
    response.json().await.map_err(|e| format!("Failed to parse response: {}", e))
}

#[command]
async fn export_ifc(state: State<'_, AppState>, options: ExportOptions) -> Result<serde_json::Value, String> {
    let client = reqwest::Client::new();
    let response = client
        .post("http://localhost:8765/api/ifc/export")
        .json(&options)
        .send()
        .await
        .map_err(|e| format!("Failed to connect to backend: {}", e))?;
    
    if !response.status().is_success() {
        let error = response.json::<serde_json::Value>().await
            .map(|v| v["message"].as_str().unwrap_or("Unknown error").to_string())
            .unwrap_or_else(|_| "Failed to export IFC".to_string());
        return Err(error);
    }
    
    response.json().await.map_err(|e| format!("Failed to parse response: {}", e))
}

#[command]
async fn export_cad(state: State<'_, AppState>, options: ExportOptions) -> Result<serde_json::Value, String> {
    let client = reqwest::Client::new();
    let response = client
        .post("http://localhost:8765/api/cad/export")
        .json(&options)
        .send()
        .await
        .map_err(|e| format!("Failed to connect to backend: {}", e))?;
    
    if !response.status().is_success() {
        let error = response.json::<serde_json::Value>().await
            .map(|v| v["message"].as_str().unwrap_or("Unknown error").to_string())
            .unwrap_or_else(|_| "Failed to export CAD".to_string());
        return Err(error);
    }
    
    response.json().await.map_err(|e| format!("Failed to parse response: {}", e))
}

#[command]
async fn check_environment(state: State<'_, AppState>) -> Result<EnvironmentStatus, String> {
    check_environment(state).await
}

#[command]
async fn get_dialux_status(state: State<'_, AppState>) -> Result<DIALuxStatus, String> {
    let dialux_path = find_dialux_installation();
    
    if dialux_path.is_none() {
        return Ok(DIALuxStatus {
            connected: false,
            running: false,
            installed: false,
            install_path: None,
            version: None,
        });
    }

    let path = dialux_path.unwrap();
    let version = get_dialux_version(&path).await.ok();
    let running = is_dialux_running().await;

    Ok(DIALuxStatus {
        connected: true,
        running,
        installed: true,
        install_path: Some(path),
        version,
    })
}

#[command]
async fn pick_file(types: Vec<String>) -> Result<Option<String>, String> {
    // This would use tauri-plugin-dialog
    // For now, return a mock
    Ok(None)
}

#[command]
async fn pick_directory() -> Result<Option<String>, String> {
    // This would use tauri-plugin-dialog
    Ok(None)
}

#[command]
async fn open_folder(path: String) -> Result<(), String> {
    tauri::plugin_opener::open(path).map_err(|e| e.to_string())
}

#[command]
async fn copy_to_clipboard(paths: Vec<String>) -> Result<(), String> {
    // Use tauri-plugin-clipboard-manager
    Ok(())
}

#[command]
async fn get_settings() -> Result<serde_json::Value, String> {
    // Load from config file
    Ok(serde_json::json!({}))
}

#[command]
async fn save_settings(settings: serde_json::Value) -> Result<(), String> {
    // Save to config file
    Ok(())
}

#[command]
async fn get_logs(limit: usize) -> Result<Vec<String>, String> {
    Ok(vec![])
}

#[command]
async fn export_debug_info(file_path: Option<String>) -> Result<String, String> {
    Ok("debug_bundle.zip".to_string())
}

// ============================================================================
// Helper Functions
// ============================================================================

fn find_dialux_installation() -> Option<String> {
    let candidates = vec![
        r"C:\Program Files\DIAL GmbH\DIALux",
        r"C:\Program Files (x86)\DIAL GmbH\DIALux",
    ];

    for path in candidates {
        if std::path::Path::new(path).exists() {
            return Some(path.to_string());
        }
    }
    None
}

async fn get_dialux_version(path: &str) -> Result<String, String> {
    let exe_path = format!("{}\\DIALux.exe", path);
    let output = Command::new("powershell")
        .args(&[
            "-Command",
            &format!("(Get-Item '{}').VersionInfo.ProductVersion", exe_path),
        ])
        .output()
        .map_err(|e| e.to_string())?;
    
    Ok(String::from_utf8_lossy(&output.stdout).trim().to_string())
}

async fn is_dialux_running() -> bool {
    let output = Command::new("tasklist")
        .args(&["/FI", "IMAGENAME eq DIALux.exe"])
        .output()
        .ok();
    
    output.map(|o| String::from_utf8_lossy(&o.stdout).contains("DIALux.exe"))
        .unwrap_or(false)
}

// ============================================================================
// Main
// ============================================================================

fn main() {
    // Initialize tracing
    tracing_subscriber::fmt::init();

    let python_script_path = std::env::current_dir()
        .unwrap()
        .join("src")
        .join("dialux_ifc_bridge")
        .join("app.py");

    let app_state = AppState {
        python_backend: PythonBackend::new(),
        python_script_path,
        python_path: None,
    };

    tauri::Builder::default()
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_fs::init())
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_clipboard_manager::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_http::init())
        .plugin(tauri_plugin_clipboard_manager::init())
        .manage(Arc::new(Mutex::new(AppState::new())))
        .invoke_handler(generate_handler![
            check_environment,
            start_python_backend,
            load_ifc,
            load_cad,
            export_ifc,
            export_cad,
            check_environment,
            get_dialux_status,
            pick_file,
            pick_directory,
            open_folder,
            copy_to_clipboard,
            get_settings,
            save_settings,
            get_logs,
            export_debug_info,
        ])
        .setup(|app| {
            // Initialize Python backend on startup
            let app_handle = app.handle().clone();
            tauri::async_runtime::spawn(async move {
                let state = app_handle.state::<Arc<Mutex<AppState>>>();
                let state = state.lock().await;
                let _ = state.python_backend.start(state.python_path.clone(), state.python_script_path.clone()).await;
            });
            Ok(())
        })
        .on_window_event(|window, event| {
            if let WindowEvent::CloseRequested { .. } = event {
                // Stop Python backend on close
                let state = window.state::<Arc<Mutex<AppState>>>();
                let state = state.blocking_lock();
                let _ = state.python_backend.stop().await;
            }
        })
        .run(generate_context!())
        .expect("error while running tauri application");
}

impl AppState {
    fn new() -> Self {
        let python_script_path = std::env::current_dir()
            .unwrap()
            .join("src")
            .join("dialux_ifc_bridge")
            .join("app.py");

        Self {
            python_backend: PythonBackend::new(),
            python_script_path,
            python_path: None,
        }
    }
}