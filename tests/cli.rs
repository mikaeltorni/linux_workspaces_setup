//! CLI contract formerly covered by tests/test_extension_assets.py.

use std::process::Command;

fn bin() -> Command {
    Command::new(env!("CARGO_BIN_EXE_wss-tools"))
}

#[test]
fn append_and_remove_round_trip() {
    let added = bin()
        .args(["append", "linux-workspaces-setup@local"])
        .env("WS_CURRENT", "['a']")
        .output()
        .expect("append");
    assert!(
        added.status.success(),
        "stderr={}",
        String::from_utf8_lossy(&added.stderr)
    );
    let added_out = String::from_utf8_lossy(&added.stdout);
    assert!(added_out.contains("linux-workspaces-setup@local"));
    assert!(added_out.contains("'a'"));

    let removed = bin()
        .args(["remove", "linux-workspaces-setup@local"])
        .env("WS_CURRENT", "['a', 'linux-workspaces-setup@local']")
        .output()
        .expect("remove");
    assert!(removed.status.success());
    assert_eq!(String::from_utf8_lossy(&removed.stdout).trim(), "['a']");
}

#[test]
fn rejects_wrong_usage() {
    let none = bin().output().expect("no args");
    assert_eq!(none.status.code(), Some(2));
    let bad = bin().args(["update", "x"]).output().expect("bad action");
    assert_eq!(bad.status.code(), Some(2));
}

/// Reject malformed placement requests without printing a list.
/// Parameters: none.
/// Returns: None.
#[test]
fn rejects_malformed_placement_requests() {
    for args in [
        vec!["place-apps"],
        vec!["place-apps", "/nonexistent", "--managed"],
        vec!["place-apps", "/nonexistent", "--other", "x"],
    ] {
        let out = bin().args(&args).output().expect("bad placement");
        assert_eq!(out.status.code(), Some(2), "{args:?}");
        assert!(out.stdout.is_empty(), "{args:?}");
    }
}

/// Refuse unreadable lists in every operation instead of treating them as empty.
/// Parameters: none.
/// Returns: None.
#[test]
fn unreadable_lists_fail_without_output() {
    for args in [
        ["append", "x"],
        ["remove", "x"],
        ["remove-containing", "x"],
        ["place-apps", "/nonexistent"],
    ] {
        for current in ["", "not a list", "[", "['a', 'b", "['a\\tb']", "@as"] {
            let out = bin()
                .args(args)
                .env("WS_CURRENT", current)
                .output()
                .expect("unreadable list");
            assert_eq!(out.status.code(), Some(1), "{args:?} {current:?}");
            assert!(out.stdout.is_empty(), "{args:?} {current:?}");
            assert!(!out.stderr.is_empty(), "{args:?} {current:?}");
        }
        for current in ["@as []", "[]"] {
            let out = bin()
                .args(args)
                .env("WS_CURRENT", current)
                .output()
                .expect("empty list");
            assert!(out.status.success(), "{args:?} {current:?}");
        }
    }
}
