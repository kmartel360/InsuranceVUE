fn main() {
    tauri_build::try_build(
        tauri_build::Attributes::new().app_manifest(
            tauri_build::AppManifest::new().commands(&[
                "save_server_url",
                "reset_server_url",
                "get_platform_info",
                "open_email_compose",
                "open_file",
                "download_file",
                "take_dropped_file",
                "check_for_app_update",
                "install_app_update",
            ]),
        ),
    )
    .expect("failed to run tauri build");
}
