use std::process::{Child, Command};
use std::sync::Mutex;
use tauri::{Manager, RunEvent};

struct SidecarState(Mutex<Option<Child>>);

fn spawn_sidecar(app: &tauri::AppHandle) -> Option<Child> {
    // Prefer `uv run` from the project root so the FastAPI sidecar starts with deps.
    let resource_dir = app
        .path()
        .resource_dir()
        .ok()
        .and_then(|p| p.parent().map(|p| p.to_path_buf()));

    let cwd = resource_dir
        .or_else(|| std::env::current_dir().ok())
        .unwrap_or_else(|| std::path::PathBuf::from("."));

    // In `tauri dev`, cwd is typically src-tauri/; project root is parent.
    let project_root = if cwd.join("backend").exists() {
        cwd.clone()
    } else if cwd.parent().map(|p| p.join("backend").exists()).unwrap_or(false) {
        cwd.parent().unwrap().to_path_buf()
    } else {
        cwd
    };

    let mut cmd = Command::new("uv");
    cmd.current_dir(&project_root)
        .args([
            "run",
            "uvicorn",
            "backend.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8472",
        ]);

    match cmd.spawn() {
        Ok(child) => {
            eprintln!(
                "[sidecar] spawned uv uvicorn (pid {:?}) from {:?}",
                child.id(),
                project_root
            );
            Some(child)
        }
        Err(err) => {
            eprintln!("[sidecar] failed to spawn: {err}");
            None
        }
    }
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .setup(|app| {
            let child = spawn_sidecar(app.handle());
            app.manage(SidecarState(Mutex::new(child)));
            Ok(())
        })
        .build(tauri::generate_context!())
        .expect("error while building tauri application")
        .run(|app_handle, event| {
            if let RunEvent::Exit = event {
                if let Some(state) = app_handle.try_state::<SidecarState>() {
                    if let Ok(mut guard) = state.0.lock() {
                        if let Some(mut child) = guard.take() {
                            let _ = child.kill();
                        }
                    }
                }
            }
        });
}
