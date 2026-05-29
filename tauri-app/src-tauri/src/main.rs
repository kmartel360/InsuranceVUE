// Desktop entry point — delegates to lib
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    insurance_client_management_lib::run();
}
