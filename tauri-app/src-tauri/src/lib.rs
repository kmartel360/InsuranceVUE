use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    AppHandle, Manager, WebviewUrl, WebviewWindowBuilder,
};
use tauri_plugin_store::StoreExt;

const STORE_FILE: &str = "config.json";
const SERVER_URL_KEY: &str = "server_url";
const SETUP_HTML: &str = "ui/setup.html";

#[tauri::command]
fn save_server_url(app: AppHandle, url: String) -> Result<(), String> {
    let store = app.store(STORE_FILE).map_err(|e| e.to_string())?;
    store.set(SERVER_URL_KEY, url.clone());
    store.save().map_err(|e| e.to_string())?;
    // Close setup window and open main window
    open_main_window(&app, &url).map_err(|e| e.to_string())?;
    if let Some(w) = app.get_webview_window("setup") {
        let _ = w.close();
    }
    Ok(())
}

fn open_main_window(app: &AppHandle, url: &str) -> tauri::Result<()> {
    let parsed = tauri::Url::parse(url)
        .unwrap_or_else(|_| tauri::Url::parse("about:blank").unwrap());
    let _win = WebviewWindowBuilder::new(app, "main", WebviewUrl::External(parsed))
        .title("Insurance Client Management")
        .inner_size(1400.0, 900.0)
        .min_inner_size(900.0, 600.0)
        .center()
        .build()?;
    Ok(())
}

fn open_setup_window(app: &AppHandle) -> tauri::Result<()> {
    let _win = WebviewWindowBuilder::new(
        app,
        "setup",
        WebviewUrl::App(SETUP_HTML.into()),
    )
    .title("Insurance — Server Setup")
    .inner_size(480.0, 340.0)
    .resizable(false)
    .center()
    .build()?;
    Ok(())
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_store::Builder::default().build())
        .plugin(tauri_plugin_opener::init())
        .plugin(tauri_plugin_updater::Builder::new().build())
        .setup(|app| {
            // Build tray menu
            let change = MenuItem::with_id(app, "change_server", "Change Server…", true, None::<&str>)?;
            let quit   = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
            let menu   = Menu::with_items(app, &[&change, &quit])?;
            let _tray  = TrayIconBuilder::new()
                .menu(&menu)
                .on_menu_event(|app, event| match event.id.as_ref() {
                    "change_server" => {
                        // Remove saved URL and show setup
                        if let Ok(store) = app.store(STORE_FILE) {
                            store.delete(SERVER_URL_KEY);
                            let _ = store.save();
                        }
                        // Close main window if open
                        if let Some(w) = app.get_webview_window("main") {
                            let _ = w.close();
                        }
                        let _ = open_setup_window(app);
                    }
                    "quit" => app.exit(0),
                    _ => {}
                })
                .build(app)?;

            // Check if server URL is already configured
            let store = app.store(STORE_FILE)?;
            let saved_url: Option<String> = store
                .get(SERVER_URL_KEY)
                .and_then(|v| v.as_str().map(|s| s.to_string()));

            match saved_url {
                Some(url) if !url.is_empty() => open_main_window(app.handle(), &url)?,
                _ => open_setup_window(app.handle())?,
            }

            Ok(())
        })
        .invoke_handler(tauri::generate_handler![save_server_url])
        .run(tauri::generate_context!())
        .expect("error while running tauri application");
}
