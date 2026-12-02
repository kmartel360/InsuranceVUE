use serde::Serialize;
use tauri::AppHandle;

#[cfg(target_os = "android")]
const ANDROID_UPDATE_MANIFEST_URL: &str =
    "https://github.com/kmartel360/InsuranceVUE/releases/latest/download/android-latest.json";

#[cfg(target_os = "android")]
const ALLOWED_APK_URL_PREFIX: &str =
    "https://github.com/kmartel360/InsuranceVUE/releases/";

#[derive(Serialize, Clone)]
#[serde(rename_all = "camelCase")]
pub struct UpdateCheckResult {
    pub available: bool,
    pub current_version: String,
    pub latest_version: Option<String>,
    pub notes: Option<String>,
    pub platform: &'static str,
}

#[cfg(target_os = "android")]
#[derive(serde::Deserialize)]
struct AndroidUpdateManifest {
    version: String,
    notes: Option<String>,
    apk_url: String,
    sha256: String,
}

#[cfg(target_os = "android")]
async fn fetch_android_manifest() -> Result<AndroidUpdateManifest, String> {
    let client = tauri_plugin_http::reqwest::Client::builder()
        .user_agent("InsureManager-Android-Updater")
        .build()
        .map_err(|e| format!("Could not initialize HTTP client: {e}"))?;

    let resp = client
        .get(ANDROID_UPDATE_MANIFEST_URL)
        .send()
        .await
        .map_err(|e| format!("Could not reach GitHub Releases: {e}"))?;

    if !resp.status().is_success() {
        return Err(format!(
            "Update manifest request failed with HTTP {}",
            resp.status()
        ));
    }

    resp.json::<AndroidUpdateManifest>()
        .await
        .map_err(|e| format!("Invalid android-latest.json manifest: {e}"))
}

#[cfg(target_os = "android")]
fn sha256_hex(bytes: &[u8]) -> String {
    use sha2::{Digest, Sha256};

    let digest = Sha256::digest(bytes);
    let mut out = String::with_capacity(digest.len() * 2);
    for b in digest {
        use std::fmt::Write;
        let _ = write!(&mut out, "{b:02x}");
    }
    out
}

/// Check GitHub Releases for a newer Windows or Android app build.
#[tauri::command]
pub async fn check_for_app_update(app: AppHandle) -> Result<UpdateCheckResult, String> {
    let current_version = app.package_info().version.to_string();

    #[cfg(desktop)]
    {
        use tauri_plugin_updater::UpdaterExt;

        let updater = app
            .updater()
            .map_err(|e| format!("Could not initialize updater: {e}"))?;

        match updater
            .check()
            .await
            .map_err(|e| format!("Could not check for updates: {e}"))?
        {
            Some(update) => Ok(UpdateCheckResult {
                available: true,
                current_version,
                latest_version: Some(update.version),
                notes: update.body,
                platform: std::env::consts::OS,
            }),
            None => Ok(UpdateCheckResult {
                available: false,
                current_version,
                latest_version: None,
                notes: None,
                platform: std::env::consts::OS,
            }),
        }
    }

    #[cfg(target_os = "android")]
    {
        let manifest = fetch_android_manifest().await?;
        let current = semver::Version::parse(&current_version)
            .map_err(|e| format!("Invalid local app version '{current_version}': {e}"))?;
        let latest_str = manifest.version.trim().trim_start_matches('v');
        let latest = semver::Version::parse(latest_str)
            .map_err(|e| format!("Invalid remote version '{}': {e}", manifest.version))?;

        let available = latest > current;
        Ok(UpdateCheckResult {
            available,
            current_version,
            latest_version: if available {
                Some(latest.to_string())
            } else {
                None
            },
            notes: if available { manifest.notes } else { None },
            platform: "android",
        })
    }

    #[cfg(not(any(desktop, target_os = "android")))]
    {
        Ok(UpdateCheckResult {
            available: false,
            current_version,
            latest_version: None,
            notes: None,
            platform: std::env::consts::OS,
        })
    }
}

/// Download, verify, and install the latest update from GitHub Releases.
/// - Windows: verifies minisign signature via `tauri-plugin-updater`, installs, and restarts.
/// - Android: downloads the `.apk`, verifies SHA-256 against `android-latest.json`, saves to
///   `Downloads/InsureManager/`, and opens Android's native Package Installer.
#[tauri::command]
pub async fn install_app_update(app: AppHandle) -> Result<String, String> {
    #[cfg(desktop)]
    {
        use tauri_plugin_updater::UpdaterExt;

        let updater = app
            .updater()
            .map_err(|e| format!("Could not initialize updater: {e}"))?;

        let update = updater
            .check()
            .await
            .map_err(|e| format!("Could not check for updates: {e}"))?
            .ok_or_else(|| "You are already running the latest version.".to_string())?;

        let version = update.version.clone();
        update
            .download_and_install(|_, _| {}, || {})
            .await
            .map_err(|e| format!("Failed to install update v{version}: {e}"))?;

        let app_handle = app.clone();
        tauri::async_runtime::spawn(async move {
            tokio::time::sleep(std::time::Duration::from_millis(300)).await;
            app_handle.restart();
        });

        Ok(format!("Installed v{version}. Restarting InsureManager…"))
    }

    #[cfg(target_os = "android")]
    {
        use tauri_plugin_android_fs::{AndroidFsExt, PublicGeneralPurposeDir};

        let manifest = fetch_android_manifest().await?;
        let current_str = app.package_info().version.to_string();
        let current = semver::Version::parse(&current_str)
            .map_err(|e| format!("Invalid local app version '{current_str}': {e}"))?;
        let latest_str = manifest.version.trim().trim_start_matches('v');
        let latest = semver::Version::parse(latest_str)
            .map_err(|e| format!("Invalid remote version '{}': {e}", manifest.version))?;

        if latest <= current {
            return Err("You are already running the latest version.".to_string());
        }

        if !manifest.apk_url.starts_with(ALLOWED_APK_URL_PREFIX) {
            return Err("Refused update: APK URL is outside the trusted GitHub repository.".to_string());
        }

        let expected_sha = manifest.sha256.trim().to_ascii_lowercase();
        if expected_sha.len() != 64 || !expected_sha.chars().all(|c| c.is_ascii_hexdigit()) {
            return Err("Refused update: android-latest.json is missing a valid SHA-256 checksum.".to_string());
        }

        let client = tauri_plugin_http::reqwest::Client::builder()
            .user_agent("InsureManager-Android-Updater")
            .build()
            .map_err(|e| format!("Could not initialize HTTP client: {e}"))?;

        let resp = client
            .get(&manifest.apk_url)
            .send()
            .await
            .map_err(|e| format!("Could not download Android APK: {e}"))?;

        if !resp.status().is_success() {
            return Err(format!(
                "APK download failed with HTTP {}",
                resp.status()
            ));
        }

        let apk_bytes = resp
            .bytes()
            .await
            .map_err(|e| format!("Failed reading APK download: {e}"))?;

        let actual_sha = sha256_hex(&apk_bytes);
        if actual_sha != expected_sha {
            return Err(
                "APK integrity check failed (SHA-256 mismatch). Update aborted.".to_string(),
            );
        }

        let rel_path = format!("InsureManager/InsureManager-v{latest}.apk");
        let api = app.android_fs();
        let granted = api
            .public_storage()
            .request_permission()
            .map_err(|e| format!("Storage permission error: {e}"))?;
        if !granted {
            return Err("Storage permission was denied.".to_string());
        }

        let uri = api
            .public_storage()
            .write_new(
                None,
                PublicGeneralPurposeDir::Download,
                &rel_path,
                Some("application/vnd.android.package-archive"),
                &apk_bytes,
            )
            .map_err(|e| format!("Could not save APK to Downloads: {e}"))?;

        api.opener()
            .open_file(&uri)
            .map_err(|e| format!("Saved APK to Downloads/{rel_path}, but could not launch installer: {e}"))?;

        Ok(format!(
            "Opening Android installer for v{latest} (saved to Downloads/{rel_path})."
        ))
    }

    #[cfg(not(any(desktop, target_os = "android")))]
    {
        let _ = app;
        Err("Built-in updates are not supported on this platform.".to_string())
    }
}
