//! Auto Move Windows placement list (`wss-tools place-apps <home> ...`).

use std::path::Path;

use crate::gsettings_strv::{parse_strv, unique_values};

/// System directories searched after the target user's own applications.
const SYSTEM_APPLICATION_DIRS: [&str; 3] = [
    "/usr/local/share/applications",
    "/usr/share/applications",
    "/var/lib/snapd/desktop/applications",
];

/// Placement used when no master selection was handed over. Both Git clients
/// belong on visible workspace 3; the stored number is one-based.
const DEFAULT_SELECTION: &str =
    "gitkraken.desktop|gitkraken_gitkraken.desktop=3;smartgit.desktop=3";

/// Both Monkeytype web-app IDs, so the window is placed as soon as it exists.
const MONKEYTYPE_IDS: [&str; 2] = [
    "monkeytype.desktop",
    "chrome-picebhhlijnlefeleilfbanaghjlkkna-Default.desktop",
];
const MONKEYTYPE_WORKSPACE: &str = "7";

/// Typed `place-apps` request.
#[derive(Debug, PartialEq)]
pub struct Request {
    home: String,
    managed: Option<String>,
    selected: String,
}

/// Parse the `place-apps` operands.
/// Parameters: args - tokens after the subcommand.
/// Returns: the typed request, or none for invalid usage.
pub fn parse_request(args: &[String]) -> Option<Request> {
    let (home, options) = args.split_first()?;
    let mut request = Request {
        home: home.clone(),
        managed: None,
        selected: String::new(),
    };
    for pair in options.chunks(2) {
        match pair {
            [name, value] if name == "--managed" => request.managed = Some(value.clone()),
            [name, value] if name == "--selected" => request.selected = value.clone(),
            _ => return None,
        }
    }
    Some(request)
}

/// Find the first candidate with an installed desktop entry.
/// Parameters: home - target home; candidates - desktop IDs in preference order.
/// Returns: the first installed ID, or none.
fn first_installed<'a>(home: &str, candidates: &'a str) -> Option<&'a str> {
    let user_dir = Path::new(home).join(".local/share/applications");
    candidates.split('|').find(|id| {
        !id.is_empty()
            && (user_dir.join(id).is_file()
                || SYSTEM_APPLICATION_DIRS
                    .iter()
                    .any(|dir| Path::new(dir).join(id).is_file()))
    })
}

/// Check whether an entry places the given app on workspaces 1 to 9.
/// Parameters: entry - stored `id:number`; id - desktop ID.
/// Returns: true when the entry belongs to the app.
fn places(entry: &str, id: &str) -> bool {
    match entry.rsplit_once(':') {
        Some((stored, number)) => stored == id && matches!(number.as_bytes(), [b'1'..=b'9']),
        None => false,
    }
}

/// Apply managed, selected and built-in placements to the stored list.
/// Parameters: raw - current GSettings text; request - typed placement request.
/// Returns: the new list with unrelated entries in their original order, or none when
/// the current text is unreadable.
pub fn place_apps(raw: &str, request: &Request) -> Option<Vec<String>> {
    let mut entries = parse_strv(raw)?;
    let selection = match &request.managed {
        Some(managed) => {
            let owned: Vec<&str> = managed
                .split(|c: char| c == ';' || c == '|' || c.is_whitespace())
                .filter(|id| !id.is_empty())
                .collect();
            entries.retain(|entry| !owned.iter().any(|id| places(entry, id)));
            request.selected.as_str()
        }
        None => DEFAULT_SELECTION,
    };
    for group in selection.split(';') {
        let Some((candidates, workspace)) = group.rsplit_once('=') else {
            continue;
        };
        if !matches!(workspace.as_bytes(), [b'1'..=b'9']) {
            continue;
        }
        if let Some(id) = first_installed(&request.home, candidates) {
            entries.push(format!("{id}:{workspace}"));
        }
    }
    entries.retain(|entry| !MONKEYTYPE_IDS.iter().any(|id| places(entry, id)));
    entries.extend(
        MONKEYTYPE_IDS
            .iter()
            .map(|id| format!("{id}:{MONKEYTYPE_WORKSPACE}")),
    );
    Some(unique_values(entries))
}
