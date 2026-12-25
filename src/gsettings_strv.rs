//! GSettings string-array helpers (`wss-tools append|remove|remove-containing <value>`).

use std::collections::HashSet;
use std::env;

use crate::app_placement;
use crate::logging;

/// Parse `gsettings get` string-array output (`@as [...]` or `[...]`).
/// Parameters: raw - text printed by gsettings.
/// Returns: the items, or none when the text is not a readable string array.
pub fn parse_strv(raw: &str) -> Option<Vec<String>> {
    let value = raw.trim();
    pythonish_list(value.strip_prefix("@as ").unwrap_or(value))
}

/// Read a bracketed list of quoted strings.
/// Parameters: value - list text without a type prefix.
/// Returns: the items, or none for malformed text or an unsupported escape.
fn pythonish_list(value: &str) -> Option<Vec<String>> {
    let value = value.trim();
    if !value.starts_with('[') || !value.ends_with(']') {
        return None;
    }
    let inner = value[1..value.len() - 1].trim();
    if inner.is_empty() {
        return Some(Vec::new());
    }

    let mut items = Vec::new();
    let mut chars = inner.chars().peekable();
    while let Some(&ch) = chars.peek() {
        if ch.is_whitespace() || ch == ',' {
            chars.next();
            continue;
        }
        let quote = chars.next()?;
        if quote != '\'' && quote != '"' {
            return None;
        }
        let mut out = String::new();
        let mut closed = false;
        while let Some(c) = chars.next() {
            if c == '\\' {
                let escaped = chars.next()?;
                // Decoding other escapes wrongly would rewrite the user's entry.
                if !matches!(escaped, '\\' | '\'' | '"') {
                    return None;
                }
                out.push(escaped);
                continue;
            }
            if c == quote {
                closed = true;
                break;
            }
            out.push(c);
        }
        if !closed {
            return None;
        }
        items.push(out);
    }
    Some(items)
}

/// De-duplicate while preserving first appearance.
pub fn unique_values(values: Vec<String>) -> Vec<String> {
    let mut seen = HashSet::new();
    let mut out = Vec::new();
    for v in values {
        if seen.insert(v.clone()) {
            out.push(v);
        }
    }
    out
}

/// Append `value` when non-empty and not already present.
/// Parameters: raw - current GSettings text; value - entry to add.
/// Returns: the new list, or none when the current text is unreadable.
pub fn append_strv(raw: &str, value: &str) -> Option<Vec<String>> {
    let mut current = parse_strv(raw)?;
    if !value.is_empty() {
        current.push(value.to_string());
    }
    Some(unique_values(current))
}

/// Remove every occurrence of `value`.
/// Parameters: raw - current GSettings text; value - entry to remove.
/// Returns: the remaining items, or none when the current text is unreadable.
pub fn remove_strv(raw: &str, value: &str) -> Option<Vec<String>> {
    let mut items = parse_strv(raw)?;
    items.retain(|item| item != value);
    Some(items)
}

/// Serialize values for `gsettings set` (Python `repr` style single quotes).
pub fn format_strv(values: &[String]) -> String {
    let parts: Vec<String> = values
        .iter()
        .map(|item| format!("'{}'", item.replace('\\', "\\\\").replace('\'', "\\'")))
        .collect();
    format!("[{}]", parts.join(", "))
}

/// Remove entries containing the requested lifecycle keybinding fragment.
/// Parameters: raw - current GSettings text; fragment - substring to remove.
/// Returns: unrelated items in original order, or none when the text is unreadable.
pub fn remove_containing(raw: &str, fragment: &str) -> Option<Vec<String>> {
    let mut items = parse_strv(raw)?;
    items.retain(|item| !item.contains(fragment));
    Some(items)
}

enum Action {
    Append,
    Remove,
    RemoveContaining,
}

/// Parse raw command shape and operation before string-array work.
/// Parameters: args - command-line tokens.
/// Returns: typed operation and operand, or none for invalid usage.
fn parse_cli(args: &[String]) -> Option<(Action, &str)> {
    if args.len() != 2 {
        return None;
    }
    let action = match args[0].as_str() {
        "append" => Action::Append,
        "remove" => Action::Remove,
        "remove-containing" => Action::RemoveContaining,
        _ => return None,
    };
    Some((action, &args[1]))
}

/// Print an edited list, or report that the current one is unreadable.
/// Parameters: result - edited items, or none for unreadable input.
/// Returns: zero after printing the list, one for unreadable input.
fn print_result(result: Option<Vec<String>>) -> i32 {
    let Some(values) = result else {
        let message = "WS_CURRENT is not a readable GSettings string array";
        logging::error(message);
        eprintln!("wss-tools: {message}");
        return 1;
    };
    println!("{}", format_strv(&values));
    0
}

/// Delegate GSettings CLI operations using WS_CURRENT from the environment.
/// Parameters: none.
/// Returns: zero with serialized array, one for an unreadable list, two for invalid command shape.
pub fn run_cli() -> i32 {
    let args: Vec<String> = env::args().skip(1).collect();
    let current = env::var("WS_CURRENT").unwrap_or_default();
    if args.first().is_some_and(|name| name == "place-apps") {
        let Some(request) = app_placement::parse_request(&args[1..]) else {
            let usage =
                "Usage: wss-tools place-apps <home> [--managed <groups>] [--selected <groups>]";
            logging::error(usage);
            eprintln!("{usage}");
            return 2;
        };
        logging::info("wss-tools place-apps");
        return print_result(app_placement::place_apps(&current, &request));
    }
    let Some((action, value)) = parse_cli(&args) else {
        logging::error("Usage: wss-tools append|remove|remove-containing <value>");
        eprintln!("Usage: wss-tools append|remove|remove-containing <value>");
        return 2;
    };
    logging::info(format!("wss-tools {} value={value}", args[0]));
    print_result(match action {
        Action::Append => append_strv(&current, value),
        Action::Remove => remove_strv(&current, value),
        Action::RemoveContaining => remove_containing(&current, value),
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Parameters: values - expected items. Returns: a parsed-list result.
    fn list(values: &[&str]) -> Option<Vec<String>> {
        Some(values.iter().map(|value| value.to_string()).collect())
    }

    /// Appending removes duplicates and keeps order. Parameters: none. Returns: None.
    #[test]
    fn append_dedupes_and_preserves_order() {
        assert_eq!(append_strv("['a']", "a"), list(&["a"]));
        assert_eq!(append_strv("@as ['one']", "two"), list(&["one", "two"]));
    }

    /// Removing drops the exact entry. Parameters: none. Returns: None.
    #[test]
    fn remove_drops_all_matches() {
        assert_eq!(
            remove_strv(
                "['a', 'linux-workspaces-setup@local']",
                "linux-workspaces-setup@local"
            ),
            list(&["a"])
        );
    }

    /// Unreadable text is refused; a valid empty list is not. Parameters: none. Returns: None.
    #[test]
    fn only_valid_lists_are_read() {
        for raw in ["", "not an array", "['a", "['a\\tb']"] {
            assert_eq!(parse_strv(raw), None, "{raw:?}");
        }
        assert_eq!(parse_strv("@as []"), list(&[]));
        assert_eq!(parse_strv("[]"), list(&[]));
        assert_eq!(parse_strv(r#"["it's", 'a\\b']"#), list(&["it's", r"a\b"]));
    }

    /// Serialized lists use GSettings quoting. Parameters: none. Returns: None.
    #[test]
    fn format_matches_gsettings_literal() {
        assert_eq!(format_strv(&["a".into(), "b".into()]), "['a', 'b']");
    }
}
