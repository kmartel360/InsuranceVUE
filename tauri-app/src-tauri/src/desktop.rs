use tauri::{
    menu::{Menu, MenuItem},
    tray::TrayIconBuilder,
    webview::PageLoadEvent,
    AppHandle, Manager, WebviewUrl, WebviewWindowBuilder,
};
use tauri_plugin_store::StoreExt;
use tauri_plugin_updater::UpdaterExt;
use tauri_plugin_window_state::{StateFlags, WindowExt as WindowStateExt};

use crate::{SERVER_URL_KEY, SETUP_HTML, STORE_FILE, WIN_LABEL};

/// Create the main desktop window, restoring window size/position/maximized state
/// for the main app window while keeping the compact Server Settings dialog centered.
pub fn create_desktop_window(
    app: &AppHandle,
    url: WebviewUrl,
    width: f64,
    height: f64,
    resizable: bool,
) -> Result<(), String> {
    let win = WebviewWindowBuilder::new(app, WIN_LABEL, url)
        .title("InsureManager")
        .inner_size(width, height)
        .min_inner_size(480.0, 320.0)
        .resizable(resizable)
        .center()
        .disable_drag_drop_handler()
        .on_page_load(|window, payload| {
            if matches!(payload.event(), PageLoadEvent::Finished) {
                #[cfg(target_os = "windows")]
                crate::outlook_drop::attach_to_window(&window);
            }
        })
        .build()
        .map_err(|e| format!("window build failed: {e}"))?;

    if resizable {
        let _ = win.restore_state(
            StateFlags::SIZE | StateFlags::POSITION | StateFlags::MAXIMIZED,
        );
    }

    #[cfg(target_os = "windows")]
    {
        crate::outlook_drop::attach_to_window(&win);
        let delayed_win = win.clone();
        tauri::async_runtime::spawn(async move {
            tokio::time::sleep(std::time::Duration::from_millis(750)).await;
            crate::outlook_drop::attach_to_window(&delayed_win);
        });
    }

    Ok(())
}

/// Navigate an existing desktop window to `url` and ensure normal main-window dimensions.
pub fn navigate_desktop(app: &AppHandle, url: &str) -> Result<(), String> {
    let parsed = tauri::Url::parse(url).map_err(|e| format!("Invalid URL '{url}': {e}"))?;
    let win = app
        .get_webview_window(WIN_LABEL)
        .ok_or_else(|| "Main window not found".to_string())?;

    win.navigate(parsed)
        .map_err(|e| format!("Navigation failed: {e}"))?;
    win.set_title("InsureManager").ok();
    win.set_resizable(true).ok();
    win.set_size(tauri::Size::Logical(tauri::LogicalSize {
        width: 1400.0,
        height: 900.0,
    }))
    .ok();
    Ok(())
}

/// Build the desktop system tray menu ("Change Server…", "Check for Updates…", "Quit").
pub fn setup_tray(app: &tauri::App) -> tauri::Result<()> {
    let change = MenuItem::with_id(app, "change_server", "Change Server…", true, None::<&str>)?;
    let check_u = MenuItem::with_id(
        app,
        "check_updates",
        "Check for Updates…",
        true,
        None::<&str>,
    )?;
    let quit = MenuItem::with_id(app, "quit", "Quit", true, None::<&str>)?;
    let menu = Menu::with_items(app, &[&change, &check_u, &quit])?;

    let mut tray = TrayIconBuilder::new().menu(&menu);
    if let Some(icon) = app.default_window_icon() {
        tray = tray.icon(icon.clone());
    }

    tray.on_menu_event(|app, event| match event.id.as_ref() {
        "change_server" => {
            if let Ok(store) = app.store(STORE_FILE) {
                store.delete(SERVER_URL_KEY);
                let _ = store.save();
            }
            if let Some(w) = app.get_webview_window(WIN_LABEL) {
                let _ = w.close();
            }
            if let Err(e) = create_desktop_window(
                app,
                WebviewUrl::App(SETUP_HTML.into()),
                480.0,
                360.0,
                false,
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
            app.exit(0);
        }
        other => eprintln!("[tauri] unknown tray event: {other}"),
    })
    .build(app)?;

    Ok(())
}

/// Spawn a silent background update check 10 seconds after desktop startup.
pub fn spawn_startup_update_check(app: AppHandle) {
    tauri::async_runtime::spawn(async move {
        tokio::time::sleep(std::time::Duration::from_secs(10)).await;
        check_for_update(app, true).await;
    });
}

/// Check GitHub Releases for a signed desktop update and prompt the user to install.
pub async fn check_for_update(app: AppHandle, silent: bool) {
    let updater = match app.updater() {
        Ok(u) => u,
        Err(e) => {
            eprintln!("[updater] could not build updater: {e}");
            if !silent {
                rfd::MessageDialog::new()
                    .set_title("Update Error")
                    .set_description(format!("Could not check for updates: {e}"))
                    .set_level(rfd::MessageLevel::Error)
                    .show();
            }
            return;
        }
    };

    match updater.check().await {
        Ok(Some(update)) => {
            let version = update.version.clone();
            let notes = update.body.clone().unwrap_or_default();
            let msg = format!(
                "Version {version} is available.\n\n{notes}\n\nWould you like to download and install it now? InsureManager will restart automatically.",
            );
            let confirmed = rfd::MessageDialog::new()
                .set_title("Update Available")
                .set_description(msg)
                .set_level(rfd::MessageLevel::Info)
                .set_buttons(rfd::MessageButtons::YesNo)
                .show()
                == rfd::MessageDialogResult::Yes;

            if confirmed {
                match update.download_and_install(|_, _| {}, || {}).await {
                    Ok(_) => app.restart(),
                    Err(e) => {
                        eprintln!("[updater] install failed: {e}");
                        rfd::MessageDialog::new()
                            .set_title("Update Failed")
                            .set_description(format!("Failed to install update: {e}"))
                            .set_level(rfd::MessageLevel::Error)
                            .show();
                    }
                }
            }
        }
        Ok(None) => {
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
                    .set_description(format!("Could not check for updates: {e}"))
                    .set_level(rfd::MessageLevel::Error)
                    .show();
            }
        }
    }
}
