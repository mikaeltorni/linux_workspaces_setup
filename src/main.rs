//! `wss-tools` — workspace installer helpers.
//!
//! ```text
//! WS_CURRENT="['a']" wss-tools append monitor-window-hotkeys@local
//! ```

mod app_placement;
mod gsettings_strv;
mod logging;

fn main() {
    let code = gsettings_strv::run_cli();
    std::process::exit(code);
}
