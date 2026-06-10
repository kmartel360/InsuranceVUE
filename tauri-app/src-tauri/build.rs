fn main() {
    tauri_build::try_build(
        tauri_build::Attributes::new().app_manifest(
            tauri_build::AppManifest::new()
                .commands(&["save_server_url", "open_email_compose"]),
        ),
    )
    .expect("failed to run tauri build");
}
