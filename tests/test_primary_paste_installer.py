"""Public installer checks for the X11 primary paste blocker."""

import os
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
COMMIT = "c4ee870d30af5c5a37f8d4a2eb05197ae7ec4a1e"


@pytest.fixture
def paste_host(tmp_path):
    """Create a user home and package, build, and service command doubles.

    Parameters: tmp_path - isolated home and command directory.
    Returns: the temporary home, command log, and installer environment.
    """
    print(f"tmp_path={tmp_path}")
    home = tmp_path / "home"
    commands = tmp_path / "commands"
    log = tmp_path / "calls"
    home.mkdir()
    commands.mkdir()
    mocks = {
        "id": 'case "${1:-}" in -un) printf "%s\\n" "$USER";; -u|-g) echo 1001;; esac',
        "getent": 'printf "%s:x:1001:1001:Test:%s:/bin/bash\\n" "$USER" "$WS_FIXTURE_HOME"',
        "apt": 'printf "apt %s\\n" "$*" >> "$WS_FIXTURE_CALLS"; exit 1',
        "dpkg": 'test "${WS_FIXTURE_DEFER:-0}" = 0',
        "git": (
            'printf "git %s\\n" "$*" >> "$WS_FIXTURE_CALLS"\n'
            'case " $* " in *" fetch "*) test "${WS_FIXTURE_FETCH_FAIL:-0}" = 0;; esac'
        ),
        "make": (
            'printf "make %s\\n" "$*" >> "$WS_FIXTURE_CALLS"\n'
            'test "$1" = -C || exit 1\n'
            'printf "#!/bin/sh\\nexit 0\\n" > "$2/xmousepasteblock"\n'
            'chmod 755 "$2/xmousepasteblock"'
        ),
        "systemctl": 'printf "systemctl %s\\n" "$*" >> "$WS_FIXTURE_CALLS"',
    }
    for command, body in mocks.items():
        script = commands / command
        script.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        script.chmod(0o755)
    env = os.environ.copy()
    env.update(
        PATH=f"{commands}:{env['PATH']}",
        HOME=str(home),
        USER="fixture",
        SUDO_USER="",
        XDG_SESSION_TYPE="x11",
        XDG_STATE_HOME=str(home / ".local/state"),
        WS_LOG_DIR=str(tmp_path / "installer-log"),
        WS_FIXTURE_HOME=str(home),
        WS_FIXTURE_CALLS=str(log),
    )
    result = (home, log, env)
    print(f"home={home}, log={log}, environment_keys={tuple(env)}")
    return result


@pytest.mark.parametrize("mode", ["fresh", "existing", "fetch-failure", "deferred"])
def test_selected_primary_paste_lifecycle(paste_host, mode):
    """Install on a clean home, reuse an executable, or report a failed step.

    Parameters: paste_host - isolated host and command doubles; mode - install case.
    Returns: None.
    """
    print(f"paste_host={paste_host[:2]}, mode={mode}")
    home, log, env = paste_host
    binary = home / ".local/bin/xmousepasteblock"
    unit = home / ".config/systemd/user/xmousepasteblock.service"
    if mode == "existing":
        binary.parent.mkdir(parents=True)
        binary.write_text("user-installed binary\n", encoding="utf-8")
        binary.chmod(0o755)
    elif mode == "fetch-failure":
        env["WS_FIXTURE_FETCH_FAIL"] = "1"
    elif mode == "deferred":
        env["WS_FIXTURE_DEFER"] = "1"

    result = subprocess.run(
        ["bash", "install.sh", "--select", "primary_paste_block"],
        cwd=ROOT, env=env, text=True, capture_output=True, timeout=20,
    )
    assert result.returncode == (1 if mode == "fetch-failure" else 0), result.stdout + result.stderr
    calls = log.read_text(encoding="utf-8") if log.exists() else ""
    if mode in {"fresh", "existing"}:
        assert binary.is_file() and os.access(binary, os.X_OK)
        assert f"ExecStart={binary}" in unit.read_text(encoding="utf-8")
        assert "enable" in calls and "xmousepasteblock.service" in calls
        if mode == "fresh":
            assert f"https://github.com/milaq/XMousePasteBlock.git {COMMIT}" in calls
            assert "make -C" in calls
        else:
            assert binary.read_text(encoding="utf-8") == "user-installed binary\n"
            assert "git " not in calls and "make " not in calls
    else:
        assert not binary.exists() and not unit.exists()
        assert "make " not in calls and "xmousepasteblock.service" not in calls
        if mode == "deferred":
            assert "requires sudo" in result.stdout
            assert "apt " not in calls and "git " not in calls
    detection = subprocess.run(
        ["bash", "install.sh", "--detect"],
        cwd=ROOT, env=env, text=True, capture_output=True, timeout=20,
    )
    state = "installed" if mode in {"fresh", "existing"} else "absent"
    assert detection.returncode == 0, detection.stderr
    assert f"primary_paste_block\t{state}" in detection.stdout.splitlines()
    print(None)


@pytest.mark.parametrize("directory_in_place_of_binary", [False, True])
def test_primary_paste_detect_requires_the_executable(paste_host, directory_in_place_of_binary):
    """Report an orphaned service as absent through the installer detector.

    Parameters: paste_host - isolated home and compiler and service doubles.
        directory_in_place_of_binary - put a directory where the binary belongs.
    Returns: None.
    """
    print(f"paste_host={paste_host[:2]}, directory_in_place_of_binary={directory_in_place_of_binary}")
    home, _, env = paste_host
    unit = home / ".config/systemd/user/xmousepasteblock.service"
    unit.parent.mkdir(parents=True)
    unit.touch()
    if directory_in_place_of_binary:
        (home / ".local/bin/xmousepasteblock").mkdir(parents=True)
    result = subprocess.run(
        ["bash", "install.sh", "--detect"],
        cwd=ROOT, env=env, text=True, capture_output=True, timeout=20,
    )
    assert result.returncode == 0, result.stderr
    assert "primary_paste_block\tabsent" in result.stdout.splitlines(), result.stdout
    print(None)
