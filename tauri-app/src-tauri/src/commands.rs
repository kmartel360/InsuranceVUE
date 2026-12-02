use base64::Engine;
use serde::Serialize;
use tauri::AppHandle;
use tauri_plugin_store::StoreExt;

#[cfg(desktop)]
use crate::DEFAULT_SERVER_URL;
use crate::{SERVER_URL_KEY, STORE_FILE};

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlatformInfo {
    pub os: &'static str,
    pub current_version: String,
    pub is_desktop: bool,
    pub is_mobile: bool,
    pub supports_outlook_com: bool,
    pub supports_updater: bool,
}

fn sanitize_filename(file_name: &str) -> String {
    let cleaned: String = file_name
        .chars()
        .map(|c| {
            if c.is_alphanumeric() || matches!(c, '.' | '-' | '_' | ' ') {
                c
            } else {
                '_'
            }
        })
        .collect();
    let trimmed = cleaned.trim().trim_start_matches('.');
    if trimmed.is_empty() {
        "document".to_string()
    } else {
        trimmed.to_string()
    }
}

#[cfg(target_os = "android")]
fn guess_mime_type(file_name: &str) -> &'static str {
    let ext = file_name
        .rsplit('.')
        .next()
        .unwrap_or("")
        .to_ascii_lowercase();
    match ext.as_str() {
        "pdf" => "application/pdf",
        "eml" => "message/rfc822",
        "docx" => "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "doc" => "application/msword",
        "xlsx" => "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "csv" => "text/csv",
        "png" => "image/png",
        "jpg" | "jpeg" => "image/jpeg",
        "webp" => "image/webp",
        "txt" => "text/plain",
        "html" | "htm" => "text/html",
        _ => "application/octet-stream",
    }
}

fn decode_base64(file_data: &str) -> Result<Vec<u8>, String> {
    base64::engine::general_purpose::STANDARD
        .decode(file_data)
        .map_err(|e| format!("Failed to decode file data: {e}"))
}

/// Report runtime platform capabilities to the hosted web app so frontend code
/// never has to guess from User-Agent strings.
#[tauri::command]
pub fn get_platform_info(app: AppHandle) -> PlatformInfo {
    PlatformInfo {
        os: std::env::consts::OS,
        current_version: app.package_info().version.to_string(),
        is_desktop: cfg!(desktop),
        is_mobile: cfg!(mobile),
        supports_outlook_com: cfg!(target_os = "windows"),
        supports_updater: cfg!(any(desktop, target_os = "android")),
    }
}

/// Persist a custom server URL (used from the desktop Server Settings dialog)
/// and navigate to it immediately.
#[tauri::command]
pub fn save_server_url(app: AppHandle, url: String) -> Result<(), String> {
    let trimmed = url.trim().to_string();
    let parsed = tauri::Url::parse(&trimmed).map_err(|e| format!("Invalid URL: {e}"))?;
    if parsed.scheme() != "https" && parsed.scheme() != "http" {
        return Err("Server URL must start with https:// or http://".to_string());
    }

    let store = app.store(STORE_FILE).map_err(|e| e.to_string())?;
    store.set(SERVER_URL_KEY, trimmed.clone());
    store.save().map_err(|e| e.to_string())?;

    #[cfg(desktop)]
    crate::desktop::navigate_desktop(&app, &trimmed)?;

    Ok(())
}

/// Clear any saved server URL override and reconnect to the default production server.
#[tauri::command]
pub fn reset_server_url(app: AppHandle) -> Result<(), String> {
    let store = app.store(STORE_FILE).map_err(|e| e.to_string())?;
    store.delete(SERVER_URL_KEY);
    store.save().map_err(|e| e.to_string())?;

    #[cfg(desktop)]
    crate::desktop::navigate_desktop(&app, DEFAULT_SERVER_URL)?;

    Ok(())
}

/// Open Outlook Classic on Windows with a pre-populated compose window and PDF/file attachment.
///
/// All user-supplied values are passed through environment variables to PowerShell —
/// never interpolated into the script — eliminating command-injection risk.
#[tauri::command]
pub fn open_email_compose(
    to: String,
    subject: String,
    body: String,
    file_name: String,
    file_data: String,
) -> Result<String, String> {
    #[cfg(target_os = "windows")]
    {
        use std::io::Write;
        use std::os::windows::process::CommandExt;

        const CREATE_NO_WINDOW: u32 = 0x0800_0000;

        let bytes = decode_base64(&file_data)?;
        let safe_name = sanitize_filename(&file_name);
        let temp_path = std::env::temp_dir().join(&safe_name);
        let temp_path_str = temp_path.to_string_lossy().to_string();

        {
            let mut f = std::fs::File::create(&temp_path)
                .map_err(|e| format!("Could not create temp file: {e}"))?;
            f.write_all(&bytes)
                .map_err(|e| format!("Could not write temp file: {e}"))?;
        }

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
            .creation_flags(CREATE_NO_WINDOW)
            .args([
                "-NonInteractive",
                "-NoProfile",
                "-WindowStyle",
                "Hidden",
                "-Command",
                ps_script,
            ])
            .env("ICM_TO", &to)
            .env("ICM_SUBJECT", &subject)
            .env("ICM_BODY", &body)
            .env("ICM_ATTACHMENT", &temp_path_str)
            .output()
            .map_err(|e| {
                format!("Could not start PowerShell: {e}. File saved to: {temp_path_str}")
            })?;

        if output.status.success() {
            Ok(temp_path_str)
        } else {
            let stderr = String::from_utf8_lossy(&output.stderr);
            Err(format!(
                "Outlook is not available ({stderr}). The file has been saved to: {temp_path_str}"
            ))
        }
    }

    #[cfg(not(target_os = "windows"))]
    {
        let _ = (to, subject, body, file_name, file_data);
        Err("Outlook Classic COM automation is only supported on Windows.".to_string())
    }
}

/// Open a file with the OS default application.
/// - Desktop: writes to temp directory and opens via `tauri-plugin-opener` (opens `.eml`
///   directly in Outlook Classic and `.pdf` in the user's default PDF viewer).
/// - Android: writes via `tauri-plugin-android-fs` and launches the system file viewer.
#[tauri::command]
pub fn open_file(app: AppHandle, file_name: String, file_data: String) -> Result<(), String> {
    let bytes = decode_base64(&file_data)?;
    let safe_name = sanitize_filename(&file_name);

    #[cfg(not(target_os = "android"))]
    {
        use std::io::Write;
        use tauri_plugin_opener::OpenerExt;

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

    #[cfg(target_os = "android")]
    {
        use tauri_plugin_android_fs::{AndroidFsExt, PublicGeneralPurposeDir};

        let mime = guess_mime_type(&safe_name);
        let api = app.android_fs();
        let granted = api
            .public_storage()
            .request_permission()
            .map_err(|e| format!("Storage permission error on Android: {e}"))?;
        if !granted {
            return Err("Storage permission was denied.".to_string());
        }
        let uri = api
            .public_storage()
            .write_new(
                None,
                PublicGeneralPurposeDir::Download,
                format!("InsureManager/{safe_name}"),
                Some(mime),
                &bytes,
            )
            .map_err(|e| format!("Could not save file on Android: {e}"))?;
        api.opener()
            .open_file(&uri)
            .map_err(|e| format!("Could not open file on Android: {e}"))?;
        Ok(())
    }
}

/// Save a file to the user's Downloads folder and return a human-readable destination path.
#[tauri::command]
pub fn download_file(
    app: AppHandle,
    file_name: String,
    file_data: String,
) -> Result<String, String> {
    let bytes = decode_base64(&file_data)?;
    let safe_name = sanitize_filename(&file_name);

    #[cfg(not(target_os = "android"))]
    {
        use std::io::Write;
        use tauri::Manager;

        let target_dir = app
            .path()
            .download_dir()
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

    #[cfg(target_os = "android")]
    {
        use tauri_plugin_android_fs::{AndroidFsExt, PublicGeneralPurposeDir};

        let mime = guess_mime_type(&safe_name);
        let rel_path = format!("InsureManager/{safe_name}");
        let api = app.android_fs();
        let granted = api
            .public_storage()
            .request_permission()
            .map_err(|e| format!("Storage permission error on Android: {e}"))?;
        if !granted {
            return Err("Storage permission was denied.".to_string());
        }
        api.public_storage()
            .write_new(
                None,
                PublicGeneralPurposeDir::Download,
                &rel_path,
                Some(mime),
                &bytes,
            )
            .map_err(|e| format!("Could not save download on Android: {e}"))?;
        Ok(format!("Downloads/{rel_path}"))
    }
}
