mod commands;
#[cfg(desktop)]
mod desktop;
mod outlook_drop;
mod updater;

use tauri::{AppHandle, WebviewUrl};
use tauri_plugin_store::StoreExt;

pub const DEFAULT_SERVER_URL: &str = "https://insure.kmartel.com";
pub const STORE_FILE: &str = "config.json";
pub const SERVER_URL_KEY: &str = "server_url";
pub const SETUP_HTML: &str = "setup.html";
pub const WIN_LABEL: &str = "main";

fn resolve_server_url(app: &AppHandle) -> String {
    if let Ok(store) = app.store(STORE_FILE) {
        if let Some(saved) = store
            .get(SERVER_URL_KEY)
            .and_then(|v| v.as_str().map(|s| s.trim().to_string()))
            .filter(|s| s.starts_with("https://") || s.starts_with("http://"))
        {
            return saved;
        }
    }
    DEFAULT_SERVER_URL.to_string()
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let builder = tauri::Builder::default()
        .manage(outlook_drop::StagedDropStore::new())
        .plugin(tauri_plugin_store::Builder::default().build())
        .plugin(tauri_plugin_opener::init());

    #[cfg(target_os = "windows")]
    let builder = builder.manage(outlook_drop::HookedHwndRegistry::new());

    #[cfg(desktop)]
    let builder = builder
        .plugin(tauri_plugin_updater::Builder::new().build())
        .plugin(tauri_plugin_window_state::Builder::default().build());

    #[cfg(target_os = "android")]
    let builder = builder
        .plugin(tauri_plugin_android_fs::init())
        .plugin(tauri_plugin_http::init());

    builder
        .setup(|app| {
            let server_url = resolve_server_url(app.handle());
            let parsed = tauri::Url::parse(&server_url)
                .unwrap_or_else(|_| tauri::Url::parse(DEFAULT_SERVER_URL).unwrap());

            #[cfg(desktop)]
            {
                desktop::setup_tray(app)?;
                desktop::create_desktop_window(
                    app.handle(),
                    WebviewUrl::External(parsed),
                    1400.0,
                    900.0,
                    true,
                )
                .map_err(|e| -> Box<dyn std::error::Error> { e.into() })?;
                desktop::spawn_startup_update_check(app.handle().clone());
            }

            #[cfg(mobile)]
            {
                tauri::WebviewWindowBuilder::new(
                    app.handle(),
                    WIN_LABEL,
                    WebviewUrl::External(parsed),
                )
                .build()?;
            }

            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            commands::get_platform_info,
            commands::save_server_url,
            commands::reset_server_url,
            commands::open_email_compose,
            commands::open_file,
            commands::download_file,
            outlook_drop::take_dropped_file,
            updater::check_for_app_update,
            updater::install_app_update,
        ])
        .run(tauri::generate_context!())
        .expect("error while running InsureManager Tauri application");
}
