#!/usr/bin/env python3
"""Tests for the Linux Workspaces Setup installer helpers."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent
SUPPORT = ROOT_DIR / ".installer-support"
HELPERS = SUPPORT / "installer_helpers.sh"
HOTKEY_CAPTURE = SUPPORT / "hotkey_capture.sh"


def run_bash(script: str, env=None) -> subprocess.CompletedProcess[str]:
    # The shared install-time helpers (run_as_target, need_cmd, …) now live in the
    # framework and are loaded by install.sh before lib/workspace_setup.sh, so the
    # harness sources them first; workspace_setup.sh then overrides its own msg().
    full = f'source {str(HELPERS)!r}\nsource {str(HOTKEY_CAPTURE)!r}\n{script}'
    return subprocess.run(
        ["bash", "-c", full],
        cwd=ROOT_DIR,
        text=True,
        capture_output=True,
        check=False,
        env=env or os.environ.copy(),
    )


def test_exports_expected_workspace_functions():
    proc = run_bash(
        """
set -euo pipefail
SCRIPT_DIR={script_dir!r}
WS_CONFIG_DIR={config_dir!r}
TARGET_USER=$(id -un)
TARGET_HOME=/tmp/linux-workspaces-test-home
source lib/workspace_setup.sh
source lib/lifecycle.sh
declare -F configure_workspace_send_extension_bindings configure_automatic_window_tiling >/dev/null
declare -F configure_app_rules_extension configure_auto_move_windows migrate_legacy_ctrl_back_tiler >/dev/null
""".format(script_dir=str(ROOT_DIR), config_dir=str(ROOT_DIR / "configs"))
    )
    assert proc.returncode == 0, proc.stderr


def _run_auto_move(home: Path, stored: str, handoff: dict[str, str]) -> list[str]:
    """Configure app placement over a fake settings store.
    Parameters: home - isolated target home with fixture desktop entries; stored - current list text; handoff - master menu variables.
    Returns: every list value written, in order.
    """
    print(f"home={home} stored={stored!r} handoff={handoff!r}")
    apps = home / ".local/share/applications"
    apps.mkdir(parents=True)
    for name in ("gitkraken.desktop", "smartgit.desktop", "monkeytype.desktop"):
        (apps / name).touch()
    env = {**os.environ, "WS_LOG_DIR": str(home / "log"), "STORED": stored}
    for name in ("WS_MANAGED_APP_WORKSPACES", "WS_SELECTED_APP_WORKSPACES"):
        env.pop(name, None)
    env.update(handoff)
    proc = run_bash(
        f"""
set -euo pipefail
TARGET_USER=$(id -un)
TARGET_HOME={str(home)!r}
source lib/workspace_setup.sh
install_auto_move_windows_extension() {{ return 0; }}
enable_shell_extension() {{ :; }}
gsettings_key_exists() {{ return 0; }}
user_gsettings() {{
  if [[ "$1" == get ]]; then printf '%s\\n' "$STORED"; else printf 'set:%s\\n' "$4"; fi
}}
configure_auto_move_windows
""",
        env=env,
    )
    assert proc.returncode == 0, proc.stderr
    result = [line[4:] for line in proc.stdout.splitlines() if line.startswith("set:")]
    print(result)
    return result


MONKEYTYPE_PINS = "'monkeytype.desktop:7', 'chrome-picebhhlijnlefeleilfbanaghjlkkna-Default.desktop:7'"


def test_standalone_auto_move_places_git_clients_and_monkeytype(tmp_path):
    """A standalone run keeps other entries and writes the built-in placement once.
    Parameters: tmp_path - isolated target home.
    Returns: None.
    """
    print(f"tmp_path={tmp_path}")
    written = _run_auto_move(tmp_path, "['other.desktop:4', 'monkeytype.desktop:1']", {})
    assert written == [
        f"['other.desktop:4', 'gitkraken.desktop:3', 'smartgit.desktop:3', {MONKEYTYPE_PINS}]"
    ]
    print(None)


def test_managed_auto_move_replaces_only_managed_apps(tmp_path):
    """The master selection replaces managed entries and Monkeytype stays on 7.
    Parameters: tmp_path - isolated target home.
    Returns: None.
    """
    print(f"tmp_path={tmp_path}")
    written = _run_auto_move(
        tmp_path,
        "['smartgit.desktop:3', 'other.desktop:4', 'gone.desktop:2']",
        {
            "WS_MANAGED_APP_WORKSPACES": "absent.desktop|smartgit.desktop;gone.desktop;monkeytype.desktop",
            "WS_SELECTED_APP_WORKSPACES": "absent.desktop|smartgit.desktop=5;gone.desktop=2;monkeytype.desktop=1;gitkraken.desktop=x",
        },
    )
    assert written == [f"['other.desktop:4', 'smartgit.desktop:5', {MONKEYTYPE_PINS}]"]
    print(None)


def test_popup_extension_is_installed_from_repository_assets(tmp_path):
    """The numbered popup copies its three files into the target home and enables itself.
    Parameters: tmp_path - isolated target home.
    Returns: None.
    """
    print(f"tmp_path={tmp_path}")
    proc = run_bash(
        f"""
set -euo pipefail
SCRIPT_DIR={str(ROOT_DIR)!r}
TARGET_USER=$(id -un)
TARGET_HOME={str(tmp_path)!r}
WS_LOG_DIR={str(tmp_path / "log")!r}
source lib/workspace_setup.sh
run_as_target() {{ "$@"; }}
enable_shell_extension() {{ printf 'enabled:%s\\n' "$1"; }}
configure_workspace_number_popup_extension
"""
    )
    assert proc.returncode == 0, proc.stderr
    assert "enabled:workspace-number-indicator@local" in proc.stdout
    name = "gnome-extensions/workspace-number-indicator@local"
    source = ROOT_DIR / "configs" / name
    installed = tmp_path / ".local/share/gnome-shell/extensions/workspace-number-indicator@local"
    files = sorted(path.name for path in installed.iterdir())
    assert files == ["extension.js", "metadata.json", "stylesheet.css"]
    assert all((installed / file).read_bytes() == (source / file).read_bytes() for file in files)
    print(None)


def test_hotkey_components_are_owned_by_hotkey_repo():
    """Screenshot and numbered workspace bindings must not be installed here."""
    setup = (ROOT_DIR / "lib" / "workspace_setup.sh").read_text(encoding="utf-8")
    lifecycle = (ROOT_DIR / "lib" / "lifecycle.sh").read_text(encoding="utf-8")
    manifest = (ROOT_DIR / "installer" / "components.sh").read_text(encoding="utf-8")

    assert "configure_screenshot_binding()" not in setup
    assert "configure_workspace_keys()" not in setup
    assert "detect_screenshot()" not in lifecycle
    assert "detect_workspace_keys()" not in lifecycle
    assert '"screenshot|' not in manifest
    assert '"workspace_keys|' not in manifest


def test_custom_workspace_bindings_configure_extension_send_mode():
    with tempfile.TemporaryDirectory() as td:
        home = Path(td) / "home"
        bin_dir = Path(td) / "bin"
        log_path = Path(td) / "gsettings.log"
        home.mkdir()
        bin_dir.mkdir()

        fake_script = r'''#!/usr/bin/env bash
printf '%s\n' "$*" >> {log_path!r}
case " $* " in
    *" get org.gnome.desktop.wm.keybindings maximize "*) printf "%s\n" "['<Super>Up', '<Alt>F10']";;
    *" get org.gnome.desktop.wm.keybindings minimize "*) printf "%s\n" "['<Alt><Super>R', '<Super>Down']";;
    *" get org.gnome.shell.extensions.tiling-assistant tile-maximize "*) printf "%s\n" "['<Super>Up', '<Control><Super>X']";;
esac
exit 0
'''
        fake_gsettings = bin_dir / "gsettings"
        fake_gsettings.write_text(fake_script.format(log_path=str(log_path)))
        fake_gsettings.chmod(0o755)

        env = os.environ.copy()
        env.update(
            {
                "PATH": f"{bin_dir}:{env.get('PATH', '')}",
                "TARGET_USER": os.environ["USER"],
                "TARGET_HOME": str(home),
                "WS_CONFIG_DIR": str(ROOT_DIR / "configs"),
                "SESSION_TYPE": "x11",
                "WS_SWITCH_BINDINGS": "1:<Super>Z|2:<Super>X",
                "WS_MOVE_BINDINGS": "1:<Super><Shift>z|2:<Super><Shift>x",
                "WS_SUPER_ARROW_MOVE_BINDINGS": "move-to-workspace-left:<Super><Shift>Left",
            }
        )

        proc = run_bash(
            """
set -euo pipefail
source lib/workspace_setup.sh
configure_workspace_send_extension_bindings >/dev/null 2>&1
""".format(script_dir=str(ROOT_DIR), config_dir=str(ROOT_DIR / "configs"))
        , env=env)
        assert proc.returncode == 0, proc.stderr

        log_text = log_path.read_text(encoding="utf-8")
        lines = [line.strip() for line in log_text.splitlines() if line.strip()]

        assert any("send-mode-workspace-bindings ['1:<Super>Z', '2:<Super>X']" in line for line in lines)


def test_workspace_send_extension_bindings_are_derived_from_workspace_config():
    with tempfile.TemporaryDirectory() as td:
        home = Path(td) / "home"
        bin_dir = Path(td) / "bin"
        log_path = Path(td) / "gsettings.log"
        home.mkdir()
        bin_dir.mkdir()

        fake_gsettings = bin_dir / "gsettings"
        fake_gsettings.write_text(
            "#!/usr/bin/env bash\n"
            f"printf '%s\\n' \"$*\" >> {str(log_path)!r}\n"
            "exit 0\n",
            encoding="utf-8",
        )
        fake_gsettings.chmod(0o755)

        env = os.environ.copy()
        env.update(
            {
                "PATH": f"{bin_dir}:{env.get('PATH', '')}",
                "TARGET_USER": os.environ["USER"],
                "TARGET_HOME": str(home),
                "WS_CONFIG_DIR": str(ROOT_DIR / "configs"),
                "WS_SWITCH_BINDINGS": "1:<Super>Z|2:<Super>X",
                "WS_MOVE_BINDINGS": "1:<Super><Shift>Z|2:<Super><Shift>X",
            }
        )

        proc = run_bash(
            """
set -euo pipefail
source lib/workspace_setup.sh
configure_workspace_send_extension_bindings >/dev/null 2>&1
""",
            env=env,
        )
        assert proc.returncode == 0, proc.stderr

        log_text = log_path.read_text(encoding="utf-8")
        assert "send-mode-workspace-bindings ['1:<Super>Z', '2:<Super>X']" in log_text
        assert "send-active-window-to-workspace-1 ['<Control><Super><Shift>Z']" in log_text
        assert "send-active-window-to-workspace-2 ['<Control><Super><Shift>X']" in log_text


def test_workspace_extension_imports_typed_hotkey_fields(tmp_path):
    """Extension mappings follow the hotkey repo's switch fields and modifier."""
    config = tmp_path / "workspace-hotkeys.conf"
    config.write_text(
        "WORKSPACE_SWITCH_1=<Alt>q\nWORKSPACE_SWITCH_2=<Super>x\n"
        "WORKSPACE_MOVE_MODIFIER=Control\n",
        encoding="utf-8",
    )
    proc = run_bash(
        f"""
set -euo pipefail
TARGET_USER=$(id -un)
TARGET_HOME={str(tmp_path)!r}
WS_COUNT=2
WS_HOTKEY_CONFIG={str(config)!r}
source {str(HOTKEY_CAPTURE)!r}
source lib/workspace_setup.sh
load_hotkey_workspace_binding_config
printf '%s\n' "$WS_SWITCH_BINDINGS" "$WS_MOVE_BINDINGS"
"""
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines() == [
        "1:<Alt>q|2:<Super>x",
        "1:<Control><Alt>q|2:<Control><Super>x",
    ]


def test_typed_hotkey_fields_keep_env_default_and_first_entry_order(tmp_path):
    """Hotkey fields resolve env first, then the first file entry, then defaults.
    Parameters: tmp_path - isolated config directory.
    Returns: None.
    """
    print(f"tmp_path={tmp_path}")
    config = tmp_path / "workspace-hotkeys.conf"
    config.write_text(
        "# note\n\nWORKSPACE_SWITCH_1=<Alt>q\r\nWORKSPACE_SWITCH_1=<Alt>z\n"
        "WORKSPACE_SWITCH_2=\nWORKSPACE_SWITCH_4=<Super><Shift>j",
        encoding="utf-8",
    )
    proc = run_bash(
        f"""
set -euo pipefail
TARGET_USER=$(id -un)
TARGET_HOME={str(tmp_path)!r}
WS_COUNT=5
WS_HOTKEY_CONFIG={str(config)!r}
WORKSPACE_SWITCH_5='<Alt>n'
source {str(HOTKEY_CAPTURE)!r}
source lib/workspace_setup.sh
load_hotkey_workspace_binding_config
printf '%s\n' "$WS_SWITCH_BINDINGS" "$WS_MOVE_BINDINGS"
"""
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines() == [
        "1:<Alt>q|3:<Super>C|4:<Super><Shift>j|5:<Alt>n",
        "1:<Alt><Shift>q|3:<Super><Shift>c|5:<Alt><Shift>n",
    ]
    print(None)


def test_listing_output_is_not_mixed_with_binding_config_notice(tmp_path):
    """A workspace binding config never adds its notice to query output.
    Parameters: tmp_path - isolated home and config directory.
    Returns: None.
    """
    print(f"tmp_path={tmp_path}")
    config = tmp_path / "bindings.conf"
    config.write_text("WS_COUNT=8\n", encoding="utf-8")
    env = {**os.environ, "HOME": str(tmp_path), "WS_BINDING_CONFIG": str(config), "WS_LOG_DIR": str(tmp_path)}
    proc = subprocess.run(
        ["bash", "install.sh", "--list-components"],
        cwd=ROOT_DIR, text=True, capture_output=True, check=False, env=env,
    )
    assert proc.returncode == 0, proc.stderr
    assert "Sourcing workspace binding config" in proc.stderr
    assert "==>" not in proc.stdout
    print(None)


def test_friendly_accelerators_are_normalized_to_gsettings_form():
    proc = run_bash(
        """
set -euo pipefail
TARGET_USER=$(id -un)
TARGET_HOME=/tmp/linux-workspaces-test-home
source lib/workspace_setup.sh
normalize_accelerator 'super+z'
normalize_accelerator 'ctrl+alt+t'
normalize_accelerator 'super+shift+Left'
normalize_accelerator '<Super><Shift>R'
normalize_accelerator 'Print'
normalize_accelerator 'aring'
normalize_accelerator ''
"""
    )
    assert proc.returncode == 0, proc.stderr
    lines = proc.stdout.splitlines()
    assert lines[0] == "<Super>z"
    assert lines[1] == "<Control><Alt>t"
    assert lines[2] == "<Super><Shift>Left"
    assert lines[3] == "<Super><Shift>R"
    assert lines[4] == "Print"
    assert lines[5] == "aring"
    assert lines[6] == ""


def test_friendly_workspace_bindings_apply_to_extension_send_mode():
    with tempfile.TemporaryDirectory() as td:
        home = Path(td) / "home"
        bin_dir = Path(td) / "bin"
        log_path = Path(td) / "gsettings.log"
        home.mkdir()
        bin_dir.mkdir()

        fake_gsettings = bin_dir / "gsettings"
        fake_gsettings.write_text(
            "#!/usr/bin/env bash\n"
            f"printf '%s\\n' \"$*\" >> {str(log_path)!r}\n"
            "exit 0\n",
            encoding="utf-8",
        )
        fake_gsettings.chmod(0o755)

        env = os.environ.copy()
        env.update(
            {
                "PATH": f"{bin_dir}:{env.get('PATH', '')}",
                "TARGET_USER": os.environ["USER"],
                "TARGET_HOME": str(home),
                "WS_CONFIG_DIR": str(ROOT_DIR / "configs"),
                "WS_SWITCH_BINDINGS": "1:super+z|2:super+x",
            }
        )

        proc = run_bash(
            """
set -euo pipefail
source lib/workspace_setup.sh
configure_workspace_send_extension_bindings >/dev/null 2>&1
""",
            env=env,
        )
        assert proc.returncode == 0, proc.stderr
        lines = log_path.read_text(encoding="utf-8").splitlines()
        assert any("send-mode-workspace-bindings ['1:<Super>z', '2:<Super>x']" in line for line in lines)


def test_albert_and_paste_block_components_exist():
    proc = run_bash(
        """
set -euo pipefail
TARGET_USER=$(id -un)
TARGET_HOME=/tmp/linux-workspaces-test-home
source lib/workspace_setup.sh
declare -F configure_albert_keybindings configure_primary_paste_block >/dev/null
"""
    )
    assert proc.returncode == 0, proc.stderr
    components = (ROOT_DIR / "installer" / "components.sh").read_text(encoding="utf-8")
    assert "albert|Albert launcher toggle binding|on|configure_albert_keybindings" in components
    assert "primary_paste_block|Block middle-click primary paste|on|configure_primary_paste_block" in components


def test_albert_binding_uses_configured_accelerator():
    with tempfile.TemporaryDirectory() as td:
        home = Path(td) / "home"
        bin_dir = Path(td) / "bin"
        log_path = Path(td) / "gsettings.log"
        home.mkdir()
        bin_dir.mkdir()

        fake_gsettings = bin_dir / "gsettings"
        fake_gsettings.write_text(
            "#!/usr/bin/env bash\n"
            f"printf '%s\\n' \"$*\" >> {str(log_path)!r}\n"
            "case \" $* \" in *' get '*) printf '%s\\n' '[]';; esac\n"
            "exit 0\n",
            encoding="utf-8",
        )
        fake_gsettings.chmod(0o755)

        env = os.environ.copy()
        env.update(
            {
                "PATH": f"{bin_dir}:{env.get('PATH', '')}",
                "TARGET_USER": os.environ["USER"],
                "TARGET_HOME": str(home),
                "WS_CONFIG_DIR": str(ROOT_DIR / "configs"),
                "WS_ALBERT_TOGGLE_BINDING": "super+space",
            }
        )

        proc = run_bash(
            """
set -euo pipefail
source lib/workspace_setup.sh
configure_albert_keybindings >/dev/null 2>&1
""",
            env=env,
        )
        assert proc.returncode == 0, proc.stderr
        log_text = log_path.read_text(encoding="utf-8")
        assert "binding '<Super>space'" in log_text
        assert "command 'albert toggle'" in log_text


def test_workspace_assets_and_delegation_are_present():
    assert not (ROOT_DIR / "src/tiler.rs").exists()
    assert (ROOT_DIR / "src/main.rs").is_file()
    assert not (ROOT_DIR / "configs/window-hotkeys/ctrl_back_tile_right.py").exists()
    assert not (ROOT_DIR / "configs/window-hotkeys/ctrl_back_event_state.py").exists()
    assert not (ROOT_DIR / "configs/window-hotkeys/input_device_paths.py").exists()
    setup = (ROOT_DIR / "lib/workspace_setup.sh").read_text(encoding="utf-8")
    assert "AWT_BINDING:-<Super>t" in setup
    assert 'bash "$installer" "$AWT_BINDING"' in setup


def test_duplicate_pointer_tiler_is_not_a_workspace_component():
    manifest = (ROOT_DIR / "installer/components.sh").read_text(encoding="utf-8")
    setup = (ROOT_DIR / "lib/workspace_setup.sh").read_text(encoding="utf-8")
    defaults = (ROOT_DIR / "installation_configs/default.json").read_text(encoding="utf-8")
    assert "ctrl_back_tiler|" not in manifest
    assert '"ctrl_back_tiler"' not in defaults
    assert "configure_ctrl_back_window_tiler_service" not in setup
    assert 'ISC_PREFLIGHT="migrate_legacy_ctrl_back_tiler"' in manifest


def test_monitor_window_extension_extracted_but_send_mode_config_stays():
    """The monitor-window-hotkeys@local extension moved to its own repository;
    this repo keeps only the send-mode key-map configuration."""
    assert not (
        ROOT_DIR / "configs/gnome-shell/extensions/monitor-window-hotkeys@local"
    ).exists()
    setup = (ROOT_DIR / "lib/workspace_setup.sh").read_text(encoding="utf-8")
    manifest = (ROOT_DIR / "installer/components.sh").read_text(encoding="utf-8")
    assert "configure_monitor_window_hotkeys_extension" not in setup
    assert "configure_workspace_send_extension_bindings" in setup
    assert "workspace_send_mode|" in manifest


def test_install_sh_does_not_keep_features_filter():
    installer = (ROOT_DIR / "install.sh").read_text(encoding="utf-8")
    assert 'SELECTED_FEATURES="${FEATURES:-}"' not in installer
    assert "component_main \"$@\"" in installer


def test_gsettings_list_mutation_uses_extracted_helper():
    setup = (ROOT_DIR / "lib/workspace_setup.sh").read_text(encoding="utf-8")
    assert "wss_bin" in setup
    assert "gsettings_strv.py" not in setup
    assert "set_gsettings_strv()" not in setup
    assert "set_extension_strv()" in setup


def test_workspace_setup_logging_is_centralized_and_best_effort():
    with tempfile.TemporaryDirectory() as td:
        env = os.environ.copy()
        env.update(
            {
                "TARGET_USER": os.environ["USER"],
                "TARGET_HOME": str(Path(td) / "home"),
                "WS_LOG_DIR": str(Path(td) / ".log"),
            }
        )

        proc = run_bash(
            """
set -euo pipefail
source lib/workspace_setup.sh
msg "installer started"
log_debug "debug detail"
log_warn "recoverable warning"
""",
            env=env,
        )
        assert proc.returncode == 0, proc.stderr
        log_text = (Path(td) / ".log" / "install.log").read_text(encoding="utf-8")
        assert "INFO installer started" in log_text
        assert "DEBUG debug detail" in log_text
        assert "WARN recoverable warning" in log_text


def _sticky_env(td: str) -> dict[str, str]:
    env = os.environ.copy()
    env["WS_LOG_DIR"] = str(Path(td) / ".log")
    return env


def test_sticky_rules_written_from_master_selection():
    """WS_MANAGED_STICKY_APPS set -> the [p] selection is serialized as JSON rules."""
    with tempfile.TemporaryDirectory() as td:
        rules_file = Path(td) / "user-rules.json"
        proc = run_bash(
            f"""
set -euo pipefail
SCRIPT_DIR={str(ROOT_DIR)!r}
WS_CONFIG_DIR={str(ROOT_DIR / "configs")!r}
TARGET_USER=$(id -un)
TARGET_HOME={td!r}
export WS_APP_RULES_USER_RULES_FILE={str(rules_file)!r}
export WS_MANAGED_STICKY_APPS='spotify.desktop|spotify_spotify.desktop;vlc.desktop'
export WS_SELECTED_STICKY_APPS='spotify.desktop|spotify_spotify.desktop'
source lib/workspace_setup.sh
write_app_rules_sticky_rules >/dev/null
""",
            env=_sticky_env(td),
        )
        assert proc.returncode == 0, proc.stderr
        import json

        payload = json.loads(rules_file.read_text(encoding="utf-8"))
        assert payload["rules"] == [
            {"appIds": ["spotify.desktop", "spotify_spotify.desktop"], "sticky": True}
        ]


def test_sticky_rules_empty_selection_writes_empty_authority_file():
    """Unmarking every [p] app writes an empty rules list (suppresses fallback)."""
    with tempfile.TemporaryDirectory() as td:
        rules_file = Path(td) / "user-rules.json"
        proc = run_bash(
            f"""
set -euo pipefail
SCRIPT_DIR={str(ROOT_DIR)!r}
WS_CONFIG_DIR={str(ROOT_DIR / "configs")!r}
TARGET_USER=$(id -un)
TARGET_HOME={td!r}
export WS_APP_RULES_USER_RULES_FILE={str(rules_file)!r}
export WS_MANAGED_STICKY_APPS='spotify.desktop|spotify_spotify.desktop'
export WS_SELECTED_STICKY_APPS=''
source lib/workspace_setup.sh
write_app_rules_sticky_rules >/dev/null
""",
            env=_sticky_env(td),
        )
        assert proc.returncode == 0, proc.stderr
        import json

        assert json.loads(rules_file.read_text(encoding="utf-8"))["rules"] == []


def test_sticky_rules_untouched_without_master_env():
    """A standalone run (WS_MANAGED_STICKY_APPS unset) must keep the existing file."""
    with tempfile.TemporaryDirectory() as td:
        rules_file = Path(td) / "user-rules.json"
        rules_file.write_text('{"rules": [{"appIds": ["x.desktop"], "sticky": true}]}')
        proc = run_bash(
            f"""
set -euo pipefail
SCRIPT_DIR={str(ROOT_DIR)!r}
WS_CONFIG_DIR={str(ROOT_DIR / "configs")!r}
TARGET_USER=$(id -un)
TARGET_HOME={td!r}
export WS_APP_RULES_USER_RULES_FILE={str(rules_file)!r}
unset WS_MANAGED_STICKY_APPS WS_SELECTED_STICKY_APPS
source lib/workspace_setup.sh
write_app_rules_sticky_rules >/dev/null
""",
            env=_sticky_env(td),
        )
        assert proc.returncode == 0, proc.stderr
        assert '"x.desktop"' in rules_file.read_text(encoding="utf-8")


def test_list_selected_sticky_apps_reads_rules_file():
    """--list-selected-sticky-apps reports the appIds in the user-rules file."""
    with tempfile.TemporaryDirectory() as td:
        root = str(ROOT_DIR)
        home = Path(td)
        rules_dir = home / ".config" / "app-rules"
        rules_dir.mkdir(parents=True)
        (rules_dir / "user-rules.json").write_text(
            '{"rules": [{"appIds": ["spotify.desktop", "spotify_spotify.desktop"], "sticky": true}]}'
        )
        proc = run_bash(
            f"""
set -euo pipefail
SCRIPT_DIR={root!r}
TARGET_HOME={td!r}
eval "$(sed -n '/^list_selected_sticky_apps()/,/^}}/p' install.sh)"
list_selected_sticky_apps
""",
        )
        assert proc.returncode == 0, proc.stderr
        lines = proc.stdout.split()
        assert "spotify.desktop" in lines
        assert "spotify_spotify.desktop" in lines


def test_list_selected_sticky_apps_falls_back_to_legacy_when_unwritten():
    """Without a rules file, a deployed extension reports the built-in fallback."""
    with tempfile.TemporaryDirectory() as td:
        root = str(ROOT_DIR)
        ext_dir = Path(td) / ".local/share/gnome-shell/extensions/app-rules@local"
        ext_dir.mkdir(parents=True)
        proc = run_bash(
            f"""
set -euo pipefail
SCRIPT_DIR={root!r}
TARGET_HOME={td!r}
eval "$(sed -n '/^list_selected_sticky_apps()/,/^}}/p' install.sh)"
list_selected_sticky_apps
""",
        )
        assert proc.returncode == 0, proc.stderr
        assert "spotify_spotify.desktop" in proc.stdout.split()
        assert "discord_discord.desktop" in proc.stdout.split()


def test_app_rules_extension_loads_user_rules_dynamically():
    """The extension must read user-rules.json and keep a legacy sticky fallback."""
    source = (ROOT_DIR / "configs/gnome-extensions/app-rules@local/extension.js").read_text(
        encoding="utf-8"
    )
    assert "user-rules.json" in source
    assert "STICKY_FALLBACK_RULES" in source
    assert "...userRules, ...RULES, ...STICKY_FALLBACK_RULES" in source
    assert "{ appIds: ['discord.desktop', 'discord_discord.desktop'], wmClasses: ['discord'], sticky: true }" in source
    assert "{ appIds: ['spotify.desktop', 'spotify_spotify.desktop'], wmClasses: ['spotify'], sticky: true }" in source
    # The always-on builtin list must no longer hardcode sticky apps.
    rules_block = source.split("const RULES = [", 1)[1].split("];", 1)[0]
    assert "sticky" not in rules_block


def test_builtin_smartgit_rule_pins_workspace_three_and_monitor_three():
    """SmartGit opens on visible workspace 3 and monitor 3."""
    source = (ROOT_DIR / "configs/gnome-extensions/app-rules@local/extension.js").read_text(
        encoding="utf-8"
    )
    assert "{ appIds: ['smartgit.desktop'], workspace: 3, monitor: 3, wmClasses: ['smartgit'] }" in source


def test_builtin_monkeytype_rule_pins_workspace_seven():
    """Monkeytype and its Chrome PWA alias open on visible workspace 7 and monitor 2."""
    source = (ROOT_DIR / "configs/gnome-extensions/app-rules@local/extension.js").read_text(
        encoding="utf-8"
    )
    assert "{ appIds: ['monkeytype.desktop', 'chrome-picebhhlijnlefeleilfbanaghjlkkna-Default.desktop'], wmClasses: ['crx_picebhhlijnlefeleilfbanaghjlkkna'], titles: ['monkeytype'], workspace: 7, monitor: 2 }" in source


def test_builtin_gitkraken_rule_pins_workspace_three_and_monitor_two():
    """GitKraken's built-in aliases carry the same fixed monitor placement."""
    source = (ROOT_DIR / "configs/gnome-extensions/app-rules@local/extension.js").read_text(
        encoding="utf-8"
    )
    assert "{ appIds: ['gitkraken.desktop', 'gitkraken_gitkraken.desktop'], workspace: 3, monitor: 2 }" in source


def test_app_rules_workspace_numbers_match_gnome_ui():
    """Rule data is one-based while the policy converts to Meta indexes."""
    extension = (ROOT_DIR / "configs/gnome-extensions/app-rules@local/extension.js").read_text(
        encoding="utf-8"
    )
    policy = ROOT_DIR / "configs/gnome-extensions/app-rules@local/workspacePolicy.js"
    script = f"""
import {{ workspaceIndexForRule }} from {policy.as_uri()!r};
console.log([1, 3, 7, 8, 0, 'bad'].map(workspaceIndexForRule).join(','));
"""

    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "0,2,6,7,-1,-1"
    assert "workspaceIndexForRule(rule.workspace)" in extension
    rules_block = extension.split("const RULES = [", 1)[1].split("];", 1)[0]
    assert "workspace: 0" not in rules_block
    assert "workspace: 2" not in rules_block
    # Visible workspace 7 is a valid 1-based pin (Monkeytype); Meta index 6.
    assert "workspace: 7" in rules_block


def test_app_rules_monitor_moves_require_a_live_mapped_window():
    """Monitor rules must fail closed before calling Mutter's native move API."""
    extension = (ROOT_DIR / "configs/gnome-extensions/app-rules@local/extension.js").read_text(
        encoding="utf-8"
    )
    policy = ROOT_DIR / "configs/gnome-extensions/app-rules@local/monitorMovePolicy.js"
    script = f"""
import {{ isWindowMoveSafe }} from {policy.as_uri()!r};

function actor(mapped = true, destroyed = false) {{
  return {{
    is_destroyed: () => destroyed,
    is_mapped: () => mapped,
  }};
}}

function window(overrides = {{}}) {{
  return {{
    is_alive: true,
    move_to_monitor: () => {{}},
    get_compositor_private: () => actor(),
    get_monitor: () => 0,
    ...overrides,
  }};
}}

const cases = [
  null,
  window({{is_alive: false}}),
  window({{get_compositor_private: () => null}}),
  window({{get_compositor_private: () => actor(true, true)}}),
  window({{get_compositor_private: () => actor(false, false)}}),
  window({{get_monitor: () => -1}}),
  window(),
];
console.log(cases.map(isWindowMoveSafe).join(','));
"""

    proc = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "false,false,false,false,false,false,true"
    assert "import { isWindowMoveSafe } from './monitorMovePolicy.js';" in extension
    assert ".unmaximize(" not in extension
    assert ".maximize(" not in extension


def _build_fake_gse_repo(tmp: Path):
    """Build a local bare repo with a gnome-46 branch whose tip is a mutable commit.
    Parameters: tmp - scratch directory.
    Returns: (bare_repo_path, pinned_sha, tip_sha) where pinned is an earlier commit.
    """
    print(f"tmp={tmp!r}")
    seed = tmp / "seed"
    subprocess.run(["git", "init", "-q", "-b", "gnome-46", str(seed)], check=True)
    ext = seed / "extensions" / "auto-move-windows"
    ext.mkdir(parents=True)
    (ext / "metadata.json").write_text('{"name":"auto-move-windows"}')
    (ext / "marker.txt").write_text("PINNED\n")
    subprocess.run(["git", "-C", str(seed), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(seed), "-c", "user.name=T", "-c", "user.email=t@e.invalid", "commit", "-qm", "pinned"], check=True)
    pinned = subprocess.run(["git", "-C", str(seed), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    (ext / "marker.txt").write_text("MUTABLE\n")
    subprocess.run(["git", "-C", str(seed), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(seed), "-c", "user.name=T", "-c", "user.email=t@e.invalid", "commit", "-qm", "mutable tip"], check=True)
    tip = subprocess.run(["git", "-C", str(seed), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    bare = tmp / "gse.git"
    subprocess.run(["git", "clone", "--bare", "-q", str(seed), str(bare)], check=True)
    result = (bare, pinned, tip)
    print(result)
    return result


def _fake_gnome_shell(tmp: Path, major: int) -> Path:
    """Write a fake gnome-shell reporting the given major version.
    Parameters: tmp - scratch dir; major - shell major version.
    Returns: bin directory to prepend to PATH.
    """
    print(f"tmp={tmp!r}, major={major!r}")
    bin_dir = tmp / f"bin{major}"
    bin_dir.mkdir()
    exe = bin_dir / "gnome-shell"
    exe.write_text(f"#!/bin/sh\necho \"GNOME Shell {major}.0\"\n")
    exe.chmod(0o755)
    print(bin_dir)
    return bin_dir


def _neutralize_github_fallback(tmp: Path) -> str:
    """Redirect the hardcoded GitHub fallback URL to a dead local path (no network).
    Parameters: tmp - scratch dir.
    Returns: gitconfig file path to use as GIT_CONFIG_GLOBAL.
    """
    print(f"tmp={tmp!r}")
    cfg = tmp / "gitconfig"
    dead = tmp / "dead.git"
    subprocess.run(["git", "config", "--file", str(cfg), f"url.{dead.as_uri()}.insteadOf", "https://github.com/GNOME/gnome-shell-extensions.git"], check=True)
    print(str(cfg))
    return str(cfg)


def _auto_move_script(home: Path, bare: Path, pin_fn: str) -> str:
    """Build the bash script exercising install_auto_move_windows_extension.
    Parameters: home - TARGET_HOME; bare - WS_AUTO_MOVE_WINDOWS_GIT_URL; pin_fn - override body for auto_move_windows_pin_sha (empty keeps the real map).
    Returns: the bash script string.
    """
    print(f"home={home!r}, bare={bare!r}, pin_fn={pin_fn!r}")
    script = """
set -uo pipefail
SCRIPT_DIR=__ROOT__
WS_CONFIG_DIR=__CONFIG__
TARGET_USER=$(id -un)
TARGET_HOME=__HOME__
source lib/workspace_setup.sh
is_root() { return 1; }
apt_install() { :; }
apt_update_once() { :; }
run_as_target() { "$@"; }
msg() { echo "$*"; }
__PINFN__
WS_AUTO_MOVE_WINDOWS_GIT_URL=__BARE__
install_auto_move_windows_extension
rc=$?
marker="$TARGET_HOME/.local/share/gnome-shell/extensions/auto-move-windows@gnome-shell-extensions.gcampax.github.com/marker.txt"
echo "rc=$rc marker=$(cat "$marker" 2>/dev/null)"
exit $rc
""".replace("__ROOT__", repr(str(ROOT_DIR))).replace("__CONFIG__", repr(str(ROOT_DIR / "configs"))).replace("__HOME__", repr(str(home))).replace("__BARE__", repr(str(bare))).replace("__PINFN__", pin_fn)
    print(script)
    return script


def test_auto_move_windows_pin_map_matches_upstream_ls_remote():
    """gnome-42..49 pins must equal the listed immutable commits; other branches fail."""
    print("parameters=none")
    proc = run_bash(
        """
set -euo pipefail
SCRIPT_DIR={sd!r}
WS_CONFIG_DIR={cd!r}
TARGET_USER=$(id -un)
TARGET_HOME=/tmp/wss-pin-map-home
source lib/workspace_setup.sh
for pair in gnome-42:69b2b703baddf67aa69c5cfdd58bb5909dbbcdce gnome-43:497d175ae928eda113f067fb0299456f1663a352 gnome-44:b5039ce277920f88087ca1b1ff212e9529efa3b5 gnome-45:b02e43d84cf7a1956d2d8cc77079a64cddef4d40 gnome-46:1b28db1283e60a2265a42087cfeb162d66705e1f gnome-47:aa8c38a1d1b3ad61ba49ffe80becb55b7f1345c7 gnome-48:778c4846ce424c125bf8a2596d7fa8116892287f gnome-49:6e4e4e39fcd0d17c59f0e2ea8fab6d5fda378354; do
  branch="${{pair%%:*}}"; sha="${{pair##*:}}"
  got="$(auto_move_windows_pin_sha "$branch")"
  test "$got" = "$sha" || {{ echo "pin mismatch $branch: $got != $sha"; exit 1; }}
done
! auto_move_windows_pin_sha gnome-50
! auto_move_windows_pin_sha gnome-40
! auto_move_windows_pin_sha master
""".format(sd=str(ROOT_DIR), cd=str(ROOT_DIR / "configs"))
    )
    assert proc.returncode == 0, proc.stderr
    print("return=0")


def test_auto_move_windows_installs_pinned_commit_not_branch_tip(tmp_path):
    """Clone + detach must land on the pinned SHA, never the mutable branch tip.
    Parameters: tmp_path - pytest scratch dir. Returns: None on assertion success.
    """
    print(f"tmp_path={tmp_path!r}")
    bare, pinned, tip = _build_fake_gse_repo(tmp_path)
    assert pinned != tip
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = _fake_gnome_shell(tmp_path, 46)
    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env['PATH']}"
    pin_fn = f'auto_move_windows_pin_sha() {{ case "$1" in gnome-46) echo {pinned!r};; *) return 1;; esac; }}'
    proc = run_bash(_auto_move_script(home, bare, pin_fn), env=env)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert "rc=0" in proc.stdout, proc.stdout
    assert "marker=PINNED" in proc.stdout, proc.stdout
    print("return=0")


def test_auto_move_windows_fails_closed_when_pin_sha_absent(tmp_path):
    """A pinned SHA missing from the clone must abort with no extension installed.
    Parameters: tmp_path - pytest scratch dir. Returns: None on assertion success.
    """
    print(f"tmp_path={tmp_path!r}")
    bare, pinned, tip = _build_fake_gse_repo(tmp_path)
    home = tmp_path / "home_bad"
    home.mkdir()
    bin_dir = _fake_gnome_shell(tmp_path, 46)
    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env['PATH']}"
    env["GIT_CONFIG_GLOBAL"] = _neutralize_github_fallback(tmp_path)
    bogus = "0" * 40
    pin_fn = f'auto_move_windows_pin_sha() {{ case "$1" in gnome-46) echo {bogus!r};; *) return 1;; esac; }}'
    proc = run_bash(_auto_move_script(home, bare, pin_fn), env=env)
    assert proc.returncode != 0, proc.stdout
    ext_dir = home / ".local/share/gnome-shell/extensions/auto-move-windows@gnome-shell-extensions.gcampax.github.com"
    assert not ext_dir.exists()
    print("return=nonzero")


def test_auto_move_windows_rejects_unpinned_branch_before_clone(tmp_path):
    """A shell major with no pin (e.g. 50) must fail closed without cloning.
    Parameters: tmp_path - pytest scratch dir. Returns: None on assertion success.
    """
    print(f"tmp_path={tmp_path!r}")
    home = tmp_path / "home_unpinned"
    home.mkdir()
    bin_dir = _fake_gnome_shell(tmp_path, 50)
    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env['PATH']}"
    env["GIT_CONFIG_GLOBAL"] = _neutralize_github_fallback(tmp_path)
    proc = run_bash(_auto_move_script(home, tmp_path / "unused.git", ""), env=env)
    assert proc.returncode != 0, proc.stdout
    ext_dir = home / ".local/share/gnome-shell/extensions/auto-move-windows@gnome-shell-extensions.gcampax.github.com"
    assert not ext_dir.exists()
    print("return=nonzero")


if __name__ == "__main__":
    tests = [t for name, t in sorted(globals().items()) if name.startswith("test_") and callable(t)]
    failed = 0
    for test_fn in tests:
        try:
            test_fn()
            print(f"PASS: {test_fn.__name__}")
        except Exception as exc:
            failed += 1
            print(f"FAIL: {test_fn.__name__} — {exc}")
    raise SystemExit(failed)
