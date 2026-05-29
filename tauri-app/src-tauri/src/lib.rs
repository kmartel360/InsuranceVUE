use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    AppHandle, Manager, WebviewUrl, WebviewWindowBuilder,
};
use tauri_plugin_store::StoreExt;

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
    WebviewWindowBuilder::new(app, WIN_LABEL, url)
        .title("Insurance Client Management")
        .inner_size(width, height)
        .min_inner_size(480.0, 320.0)
        .resizable(resizable)
        .center()
        .build()
        .map_err(|e| format!("window build failed: {e}"))?;
    eprintln!("[tauri] window created");
    Ok(())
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

// ── Entry point ──────────────────────────────────────────────────────────────

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_store::Builder::default().build())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .setup(|app| {
            eprintln!("[tauri] setup started");

            // ── Tray icon ────────────────────────────────────────────────────
            let change = MenuItem::with_id(app, "change_server", "Change Server…", true, None::<&str>)?;
            let quit   = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu   = Menu::with_items(app, &[&change, &quit])?;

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
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![save_server_url])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
