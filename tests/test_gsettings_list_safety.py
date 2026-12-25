#!/usr/bin/env python3
"""Installer list edits never overwrite a GSettings key they could not read."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]

# Every public installer path that reads a list and writes it back.
PATHS = {
    "enable-extension": ("enable_shell_extension new@local", "['new@local']"),
    "popup-component": ("configure_workspace_number_popup_extension", "['workspace-number-indicator@local']"),
    "app-rules-component": ("configure_app_rules_extension", "['app-rules@local']"),
    "albert": (
        "configure_albert_keybindings",
        "['/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/albert-aring/']",
    ),
    "placement": (
        "place_auto_move_apps",
        "['monkeytype.desktop:7', 'chrome-picebhhlijnlefeleilfbanaghjlkkna-Default.desktop:7']",
    ),
    "uninstall-albert": ("uninstall_albert", "[]"),
}


def _run_path(home: Path, command: str, stored: str | None) -> tuple[subprocess.CompletedProcess, list[str]]:
    """Run one installer path against a fake settings store.
    Parameters: home - isolated target home; command - installer function call; stored - text returned by gsettings get, or None for a failed read.
    Returns: the finished process and every gsettings set call, in order.
    """
    print(f"home={home} command={command} stored={stored!r}")
    calls = home / "set.log"
    env = {
        **os.environ,
        "WS_LOG_DIR": str(home / "log"),
        "WS_MANAGED_APP_WORKSPACES": "",
        "STORED": stored or "",
        "READ_STATUS": "1" if stored is None else "0",
        "CALLS": str(calls),
    }
    script = f"""
set -euo pipefail
SCRIPT_DIR={str(ROOT_DIR)!r}
TARGET_USER=$(id -un)
TARGET_HOME={str(home)!r}
source .installer-support/installer_helpers.sh
source lib/workspace_setup.sh
source lib/lifecycle.sh
run_as_target() {{ "$@"; }}
is_root() {{ return 1; }}
gsettings() {{
  case "$1" in
    get) [[ "$READ_STATUS" == 0 ]] && printf '%s\\n' "$STORED"; return "$READ_STATUS" ;;
    set) printf '%s\\n' "${{*:2}}" >>"$CALLS" ;;
  esac
}}
if {command}; then exit 0; else exit 7; fi
"""
    proc = subprocess.run(
        ["bash", "-c", script], cwd=ROOT_DIR, env=env, text=True, capture_output=True, check=False
    )
    written = calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []
    print(proc.returncode, written, proc.stderr)
    return proc, written


@pytest.mark.parametrize("name", PATHS)
@pytest.mark.parametrize("stored", [None, "", "not a list", "[", "['kept@local', 'cut", r"['tab\there']"])
def test_unreadable_list_is_left_unchanged(tmp_path, name, stored):
    """A failed or unreadable read writes nothing, fails and names the problem.
    Parameters: tmp_path - isolated home; name - installer path; stored - unreadable result.
    Returns: None.
    """
    print(f"tmp_path={tmp_path} name={name} stored={stored!r}")
    proc, written = _run_path(tmp_path, PATHS[name][0], stored)
    assert written == []
    assert proc.returncode == 7, proc.stderr
    assert "left unchanged" in proc.stderr
    assert "ERROR" in (tmp_path / "log/install.log").read_text(encoding="utf-8")
    print(None)


@pytest.mark.parametrize("name", PATHS)
@pytest.mark.parametrize("stored", ["@as []", "[]"])
def test_valid_empty_list_is_updated(tmp_path, name, stored):
    """A valid empty list is still edited normally.
    Parameters: tmp_path - isolated home; name - installer path; stored - empty list text.
    Returns: None.
    """
    print(f"tmp_path={tmp_path} name={name} stored={stored!r}")
    command, expected = PATHS[name]
    proc, written = _run_path(tmp_path, command, stored)
    assert proc.returncode == 0, proc.stderr
    assert written[0].endswith(f" {expected}")
    print(None)
