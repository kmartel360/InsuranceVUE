use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    AppHandle, Manager, WebviewUrl, WebviewWindowBuilder,
};
use tauri_plugin_store::StoreExt;
use tauri_plugin_updater::UpdaterExt;
use tauri_plugin_window_state::{StateFlags, WindowExt as WindowStateExt};

const STORE_FILE: &str = "config.json";
const SERVER_URL_KEY: &str = "server_url";
const SETUP_HTML: &str = "setup.html";
const WIN_LABEL: &str = "main";

// ── Helpers ─────────────────────────────────────────────────────────────────

fn load_saved_url(app: &AppHandle) -> Option<String> {
    let store = match app.store(STORE_FILE) {
        Ok(s) => s,
        Err(e) => { eprintln!("[tauri] store open failed: {e}"); return None; }
    };
    let url = store.get(SERVER_URL_KEY)
        .and_then(|v| v.as_str().map(|s| s.to_string()))
        .filter(|s| !s.is_empty());
    eprintln!("[tauri] saved server url: {:?}", url);
    url
}

fn navigate_to(app: &AppHandle, url: &str) -> Result<(), String> {
    eprintln!("[tauri] navigating to: {url}");
    let parsed = tauri::Url::parse(url)
        .map_err(|e| format!("invalid url '{url}': {e}"))?;

    let win = app.get_webview_window(WIN_LABEL)
        .ok_or_else(|| "main window not found".to_string())?;

    win.navigate(parsed).map_err(|e| format!("navigate failed: {e}"))?;
    win.set_title("Insurance Client Management").ok();
    win.set_resizable(true).ok();
    win.set_size(tauri::Size::Logical(tauri::LogicalSize { width: 1400.0, height: 900.0 })).ok();
    eprintln!("[tauri] navigate complete");
    Ok(())
}

fn create_window(
    app: &AppHandle,
    url: WebviewUrl,
    width: f64,
    height: f64,
    resizable: bool,
) -> Result<(), String> {
    eprintln!("[tauri] creating window: {url:?}");
    let win = WebviewWindowBuilder::new(app, WIN_LABEL, url)
        .title("Insurance Client Management")
        .inner_size(width, height)
        .min_inner_size(480.0, 320.0)
        .resizable(resizable)
        .center()
        .build()
        .map_err(|e| format!("window build failed: {e}"))?;

    // Restore saved size, position, and maximised state only for the main
    // resizable window. The small fixed setup window always opens centred.
    if resizable {
        let _ = win.restore_state(
            StateFlags::SIZE | StateFlags::POSITION | StateFlags::MAXIMIZED,
        );
    }

    eprintln!("[tauri] window created");
    Ok(())
}

// ── Update helper ────────────────────────────────────────────────────────────

/// Check for an update and, if one is available, prompt the user then
/// download and install it.  `silent` suppresses the "no update" dialog —
/// used for the background startup check.
async fn check_for_update(app: AppHandle, silent: bool) {
    let updater = match app.updater() {
        Ok(u) => u,
        Err(e) => {
            eprintln!("[updater] could not build updater: {e}");
            if !silent {
                rfd::MessageDialog::new()
                    .set_title("Update Error")
                    .set_description(&format!("Could not check for updates: {e}"))
                    .set_level(rfd::MessageLevel::Error)
                    .show();
            }
            return;
        }
    };

    match updater.check().await {
        Ok(Some(update)) => {
            let version = update.version.clone();
            let notes   = update.body.clone().unwrap_or_default();
            let msg = format!(
                "Version {version} is available.\n\n{notes}\n\nWould you like to download and install it now? The app will restart automatically.",
            );
            let confirmed = rfd::MessageDialog::new()
                .set_title("Update Available")
                .set_description(&msg)
                .set_level(rfd::MessageLevel::Info)
                .set_buttons(rfd::MessageButtons::YesNo)
                .show() == rfd::MessageDialogResult::Yes;

            if confirmed {
                eprintln!("[updater] downloading {version}…");
                match update.download_and_install(|_, _| {}, || {}).await {
                    Ok(_) => {
                        eprintln!("[updater] install complete — restarting");
                        app.restart();
                    }
                    Err(e) => {
                        eprintln!("[updater] install failed: {e}");
                        rfd::MessageDialog::new()
                            .set_title("Update Failed")
                            .set_description(&format!("Failed to install update: {e}"))
                            .set_level(rfd::MessageLevel::Error)
                            .show();
                    }
                }
            }
        }
        Ok(None) => {
            eprintln!("[updater] already up to date");
            if !silent {
                rfd::MessageDialog::new()
                    .set_title("No Updates")
                    .set_description("You're running the latest version.")
                    .set_level(rfd::MessageLevel::Info)
                    .show();
            }
        }
        Err(e) => {
            eprintln!("[updater] check failed: {e}");
            if !silent {
                rfd::MessageDialog::new()
                    .set_title("Update Check Failed")
                    .set_description(&format!("Could not check for updates: {e}"))
                    .set_level(rfd::MessageLevel::Error)
                    .show();
            }
        }
    }
}

// ── Tauri commands ───────────────────────────────────────────────────────────

/// Called from setup.html when the user clicks Connect.
#[tauri::command]
fn save_server_url(app: AppHandle, url: String) -> Result<(), String> {
    eprintln!("[tauri] save_server_url called with: {url}");

    // Validate URL first
    tauri::Url::parse(&url).map_err(|e| format!("Invalid URL: {e}"))?;

    // Persist
    let store = app.store(STORE_FILE).map_err(|e| e.to_string())?;
    store.set(SERVER_URL_KEY, url.clone());
    store.save().map_err(|e| e.to_string())?;
    eprintln!("[tauri] url saved to store");

    // Navigate the existing window to the server
    navigate_to(&app, &url)?;

    eprintln!("[tauri] save_server_url done");
    Ok(())
}

/// Open the default mail client (Outlook) with a pre-populated compose window and attachment.
///
/// `file_data` is the Base64-encoded content of the attachment.  The file is written to the
/// system temp directory, then a PowerShell script uses the Outlook COM object to open a
/// compose window with the file already attached.  All user-supplied values are passed as
/// environment variables to the PowerShell process — never interpolated into the script
/// string — so there is no command-injection risk.
///
/// Returns the absolute path of the temp file on success (useful if the caller needs to tell
/// the user where the file lives).  Returns an error string that includes the temp path when
/// Outlook is unavailable, so the caller can show a useful fallback message.
#[tauri::command]
fn open_email_compose(
    to: String,
    subject: String,
    body: String,
    file_name: String,
    file_data: String, // Base64-encoded bytes
) -> Result<String, String> {
    use std::io::Write;
    use base64::Engine;

    // 1. Decode the attachment bytes.
    let bytes = base64::engine::general_purpose::STANDARD
        .decode(&file_data)
        .map_err(|e| format!("Failed to decode attachment: {e}"))?;

    // 2. Write to a temp file.  Sanitise the filename to prevent path traversal.
    let safe_name: String = file_name
        .chars()
        .map(|c| if c.is_alphanumeric() || c == '.' || c == '-' || c == '_' { c } else { '_' })
        .collect();
    let temp_path = std::env::temp_dir().join(&safe_name);
    let temp_path_str = temp_path.to_string_lossy().to_string();

    {
        let mut f = std::fs::File::create(&temp_path)
            .map_err(|e| format!("Could not create temp file: {e}"))?;
        f.write_all(&bytes)
            .map_err(|e| format!("Could not write temp file: {e}"))?;
    }

    // 3. Open Outlook compose via PowerShell.
    //    All variable values come from environment variables — not from the script string —
    //    to eliminate any possibility of PowerShell command injection.
    let ps_script = r#"
$ErrorActionPreference = 'Stop'
try {
    $outlook = New-Object -ComObject Outlook.Application
    $mail    = $outlook.CreateItem(0)
    $mail.To      = $env:ICM_TO
    $mail.Subject = $env:ICM_SUBJECT
    $mail.Body    = $env:ICM_BODY
    if ($env:ICM_ATTACHMENT -and (Test-Path $env:ICM_ATTACHMENT)) {
        [void]$mail.Attachments.Add($env:ICM_ATTACHMENT)
    }
    $mail.Display()
} catch {
    Write-Error $_.Exception.Message
    exit 1
}
"#;

    let output = std::process::Command::new("powershell")
        .args(["-NonInteractive", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script])
        .env("ICM_TO",         &to)
        .env("ICM_SUBJECT",    &subject)
        .env("ICM_BODY",       &body)
        .env("ICM_ATTACHMENT", &temp_path_str)
        .output()
        .map_err(|e| format!("Could not start PowerShell: {e}. File saved to: {temp_path_str}"))?;

    if output.status.success() {
        Ok(temp_path_str)
    } else {
        let stderr = String::from_utf8_lossy(&output.stderr);
        Err(format!(
            "Outlook is not available ({stderr}). The file has been saved to: {temp_path_str}"
        ))
    }
}

/// Open a file with the OS default application.
///
/// Decodes the Base64 `file_data`, writes it to a temp file named `file_name`,
/// then hands it to the OS via `tauri-plugin-opener`.
#[tauri::command]
fn open_file(
    app: AppHandle,
    file_name: String,
    file_data: String, // Base64-encoded bytes
) -> Result<(), String> {
    use std::io::Write;
    use base64::Engine;
    use tauri_plugin_opener::OpenerExt;

    let bytes = base64::engine::general_purpose::STANDARD
        .decode(&file_data)
        .map_err(|e| format!("Failed to decode file: {e}"))?;

    let safe_name: String = file_name
        .chars()
        .map(|c| if c.is_alphanumeric() || c == '.' || c == '-' || c == '_' { c } else { '_' })
        .collect();
    let temp_path = std::env::temp_dir().join(&safe_name);

    {
        let mut f = std::fs::File::create(&temp_path)
            .map_err(|e| format!("Could not create temp file: {e}"))?;
        f.write_all(&bytes)
            .map_err(|e| format!("Could not write temp file: {e}"))?;
    }

    app.opener()
        .open_path(temp_path.to_string_lossy(), None::<&str>)
        .map_err(|e| format!("Could not open file: {e}"))
}

/// Save a file to the user's Downloads folder (falls back to the system temp
/// directory when the Downloads folder is unavailable).  Returns the absolute
/// path of the saved file so the caller can show it in a toast.
#[tauri::command]
fn download_file(
    app: AppHandle,
    file_name: String,
    file_data: String, // Base64-encoded bytes
) -> Result<String, String> {
    use std::io::Write;
    use base64::Engine;

    let bytes = base64::engine::general_purpose::STANDARD
        .decode(&file_data)
        .map_err(|e| format!("Failed to decode file: {e}"))?;

    let safe_name: String = file_name
        .chars()
        .map(|c| if c.is_alphanumeric() || c == '.' || c == '-' || c == '_' { c } else { '_' })
        .collect();

    // Prefer the user's Downloads folder; fall back to the system temp dir.
    let target_dir = app.path().download_dir()
        .unwrap_or_else(|_| std::env::temp_dir());
    let target_path = target_dir.join(&safe_name);
    let target_path_str = target_path.to_string_lossy().to_string();

    {
        let mut f = std::fs::File::create(&target_path)
            .map_err(|e| format!("Could not create file at {target_path_str}: {e}"))?;
        f.write_all(&bytes)
            .map_err(|e| format!("Could not write file: {e}"))?;
    }

    Ok(target_path_str)
}

// ── Entry point ──────────────────────────────────────────────────────────────

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_store::Builder::default().build())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_window_state::Builder::default().build())
        .setup(|app| {
            eprintln!("[tauri] setup started");

            // ── Tray icon ────────────────────────────────────────────────────
            let change  = MenuItem::with_id(app, "change_server", "Change Server…", true, None::<&str>)?;
            let check_u = MenuItem::with_id(app, "check_updates", "Check for Updates…", true, None::<&str>)?;
            let quit    = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu    = Menu::with_items(app, &[&change, &check_u, &quit])?;

            TrayIconBuilder::new()
                .menu(&menu)
                .on_menu_event(|app, event| {
                    eprintln!("[tauri] tray event: {}", event.id.as_ref());
                    match event.id.as_ref() {
                        "change_server" => {
                            if let Ok(store) = app.store(STORE_FILE) {
                                store.delete(SERVER_URL_KEY);
                                let _ = store.save();
                                eprintln!("[tauri] server url cleared");
                            }
                            // Close current window and reopen at setup
                            if let Some(w) = app.get_webview_window(WIN_LABEL) {
                                let _ = w.close();
                            }
                            if let Err(e) = create_window(
                                app,
                                WebviewUrl::App(SETUP_HTML.into()),
                                480.0, 340.0, false,
                            ) {
                                eprintln!("[tauri] reopen setup error: {e}");
                            }
                        }
                        "check_updates" => {
                            let app2 = app.clone();
                            tauri::async_runtime::spawn(async move {
                                check_for_update(app2, false).await;
                            });
                        }
                        "quit" => {
                            eprintln!("[tauri] quit");
                            app.exit(0);
                        }
                        other => eprintln!("[tauri] unknown tray event: {other}"),
                    }
                })
                .build(app)?;

            eprintln!("[tauri] tray built");

            // ── Initial window ───────────────────────────────────────────────
            let saved_url = load_saved_url(app.handle());

            match saved_url {
                Some(url) => {
                    eprintln!("[tauri] found saved url — opening at: {url}");
                    let parsed = tauri::Url::parse(&url)
                        .unwrap_or_else(|e| {
                            eprintln!("[tauri] url parse error: {e}");
                            tauri::Url::parse("about:blank").unwrap()
                        });
                    create_window(app.handle(), WebviewUrl::External(parsed), 1400.0, 900.0, true)
                        .unwrap_or_else(|e| eprintln!("[tauri] create_window error: {e}"));
                }
                None => {
                    eprintln!("[tauri] no saved url — showing setup");
                    create_window(
                        app.handle(),
                        WebviewUrl::App(SETUP_HTML.into()),
                        480.0, 340.0, false,
                    )
                    .unwrap_or_else(|e| eprintln!("[tauri] create_window error: {e}"));
                }
            }

            eprintln!("[tauri] setup complete");

            // ── Background update check (silent, 10s after startup) ──────────
            let app_for_update = app.handle().clone();
            tauri::async_runtime::spawn(async move {
                tokio::time::sleep(std::time::Duration::from_secs(10)).await;
                check_for_update(app_for_update, true).await;
            });

            Ok(())
        })
        .invoke_handler(tauri::generate_handler![save_server_url, open_email_compose, open_file, download_file])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
