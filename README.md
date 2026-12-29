# Linux Workspaces Setup — GNOME workspace rules and navigation

This repository is part of [Mt_stack](https://github.com/mikaeltorni/mt_stack), a collection of independent Linux setup projects.

`workspace_send_mode` requires the `monitor_window_hotkeys` component from
[Linux Monitor & Window Hotkeys](https://github.com/mikaeltorni/linux_monitor_window_hotkeys).
Mt_stack installs and verifies it when missing and reuses an existing installation.
For standalone setup, install that component first, then configure the keys here.

Linux Workspaces Setup is a GNOME workspace rules and navigation installer for users who
want numbered workspace feedback and per-application placement.

It adds a numbered popup when you change workspace, opens chosen apps on chosen
workspaces and monitors, and sets the keys that send a window to another workspace.
Install all of it or only the parts you want.

[![Last commit](https://img.shields.io/github/last-commit/mikaeltorni/linux_workspaces_setup)](https://github.com/mikaeltorni/linux_workspaces_setup/commits/master)
[![Commit activity](https://img.shields.io/github/commit-activity/m/mikaeltorni/linux_workspaces_setup)](https://github.com/mikaeltorni/linux_workspaces_setup/graphs/commit-activity)
[![Issues](https://img.shields.io/github/issues/mikaeltorni/linux_workspaces_setup)](https://github.com/mikaeltorni/linux_workspaces_setup/issues)

[Quick start](#quick-start) · [Components](#component-selection) · [Hotkeys](#default-hotkeys) · [Workspace mappings](#configure-extension-workspace-mappings) · [Environment variables](#environment-variables) · [FAQ](#gnome-workspace-rules-and-navigation-faq) · [MIT license](LICENSE.md)

## What the GNOME workspace installer adds

- A popup showing the number of the workspace you switched to.
- App rules that place windows on a workspace or monitor, or keep them on every workspace.
- Keys that send a window to another workspace without following it.
- An Albert launcher shortcut and optional same-app window tiling.
- A blocker for accidental middle-click paste on X11.

## Requirements

- **Tested on:** Ubuntu 24.04.5 LTS (x86_64) with GNOME Shell 46 on X11, the workstation VM used for verification.
- **Declared support:** GNOME Shell 45–50 (extension metadata).
- **Tools:** Bash, Python 3 and Git. Building the helper programs needs Rust 1.75+ (`Cargo.toml`), or Docker or Podman if Cargo is missing.
- **Accounts:** none. No API key is needed.

`automatic_window_tiling` is skipped unless
[Linux Automatic Window Tiling](https://github.com/mikaeltorni/linux_automatic_window_tiling)
is checked out next to this repository.

## Quick start

Run the installer as your desktop user inside your GNOME session. This installs
only the numbered popup:

```bash
git clone https://github.com/mikaeltorni/linux_workspaces_setup.git
cd linux_workspaces_setup
bash install.sh --list-components
bash install.sh --select workspace_popup
bash install.sh --detect
```

Save your work, then log out and back in to load new or updated extensions.
On X11, if the managed reload helper is installed, you can instead run
`"$HOME/.local/bin/gnome-shell-reload"` as your desktop user. It sounds a warning
before restarting GNOME Shell in place. Settings changes apply immediately.

`bash install.sh` opens a menu, and `bash install.sh --default` installs every
component without asking. You can also choose this project in the
[mt_stack](https://github.com/mikaeltorni/mt_stack) installer, which installs the
sibling projects first when needed.

The menu queries `--list-configurable-components`,
`--list-select-configure-components` and `--list-component-config-values` return
empty output because workspace components have no nested menu settings.

### Update or uninstall workspace components

```bash
git pull && bash install.sh --reconfigure workspace_popup
bash install.sh --uninstall workspace_popup
```

If a component needs a missing system package, the installer prints the command to
run with `sudo` and leaves that part out. Run the same selection again afterwards.

To update every installed component you use, list their IDs after `--reconfigure`,
separated by commas. Load an updated extension the same way as after installing. See
[what uninstalling removes](docs/installer.md#what-uninstalling-removes) for what
each component leaves behind.

## Component selection

All components are on by default. Join several IDs with commas, for example
`--select workspace_popup,app_rules`.

| Component ID | What it does |
| --- | --- |
| `workspace_popup` | Shows the workspace number when you switch |
| `app_rules` | Places app windows by [app rule](docs/app-rules.md) |
| `auto_move_windows` | Uses GNOME's Auto Move Windows extension for workspace placement |
| `workspace_send_mode` | Sets the send-to-workspace keys |
| `automatic_window_tiling` | Runs the sibling tiling installer |
| `albert` | Adds a shortcut that toggles the Albert launcher; install Albert yourself |
| `primary_paste_block` | [Blocks middle-click paste](docs/installer.md#primary-paste-blocker) on X11 |

See the [installer reference](docs/installer.md) for every command and helper.

## Default hotkeys

| Workspace | Switch | Move to | Send without switching |
|---|---|---|---|
| 1 | `<Super>Z` | `<Super><Shift>Z` | `<Control><Super><Shift>Z` |
| 2 | `<Super>X` | `<Super><Shift>X` | `<Control><Super><Shift>X` |
| 3 | `<Super>C` | `<Super><Shift>C` | `<Control><Super><Shift>C` |
| 4 | `<Super>A` | `<Super><Shift>A` | `<Control><Super><Shift>A` |
| 5 | `<Super>Q` | `<Super><Shift>Q` | `<Control><Super><Shift>Q` |
| 6 | `<Super>W` | `<Super><Shift>W` | `<Control><Super><Shift>W` |
| 7 | `<Super>E` | `<Super><Shift>E` | `<Control><Super><Shift>E` |
| 8 | `<Super>R` | `<Super><Shift>R` | `<Control><Super><Shift>R` |

[Ubuntu Hotkeys Setup](https://github.com/mikaeltorni/linux_hotkey_setup) owns the
"Switch" and "Move to" keys. This repository sets only "Send without switching" and
the send mode below.

**Send mode:** hold `Super+U`, then hold a workspace's switch key, and right-click a
window. With `Z`, the window goes to workspace 1 and you stay where you are. Release
`U` or Super to leave the mode.

The `albert` component binds the `Å` key to `albert toggle`. The defaults avoid
Ubuntu's half-screen tiling shortcuts.

## Configure extension workspace mappings

By default the installer copies your switch and move keys from
`~/.config/linux-hotkey-setup/workspace-hotkeys.conf`, so both projects match.
To use different keys here, make your own file and pass its path to the installer:

```bash
mkdir -p "$HOME/.config/linux-workspaces-setup"
cp configs/workspace-bindings.conf.example \
  "$HOME/.config/linux-workspaces-setup/workspace-bindings.conf"
# Edit the file, then apply it:
WS_BINDING_CONFIG="$HOME/.config/linux-workspaces-setup/workspace-bindings.conf" \
  bash install.sh --reconfigure workspace_send_mode,albert
```

Pass `WS_BINDING_CONFIG` each time you run the installer. Entries are
`WORKSPACE:KEYS`, separated by `|`:

```bash
WS_SWITCH_BINDINGS='1:super+z|2:super+x'
WS_MOVE_BINDINGS='1:super+shift+z|2:super+shift+x'
WS_ALBERT_TOGGLE_BINDING='super+space'
```

Write keys as `super+z` or in GNOME's form, `<Super>z`. Modifiers are `super`/`win`,
`ctrl`/`control`, `alt`, `shift`, `meta` and `hyper`, in any letter case. Single keys
such as `Print`, `Tab` or `aring` (the Å key) need no modifier.

## Environment variables

The installer reads these when it runs and does not save them. Values in your
shortcut file replace variables of the same name.

| Variable | Default | What it does |
| --- | --- | --- |
| `WS_BINDING_CONFIG` | `configs/workspace-bindings.conf` in this checkout, if present | Shortcut file to load |
| `WS_SKIP_WORKSPACE_BINDING_CONFIG` | `0` | `1` ignores the shortcut file |
| `WS_HOTKEY_CONFIG` | `~/.config/linux-hotkey-setup/workspace-hotkeys.conf` | Ubuntu Hotkeys Setup file to copy keys from |
| `WS_SWITCH_BINDINGS` | copied, or the table above | Switch keys that send mode uses |
| `WS_MOVE_BINDINGS` | copied, or the table above | Move keys; Control is added for "send without switching" |
| `WS_COUNT` | `8` | Number of workspaces whose keys are copied |
| `WS_ALBERT_TOGGLE_BINDING` | `aring` | Albert shortcut |
| `WS_ALBERT_TOGGLE_COMMAND` | `albert toggle` | Command the shortcut runs |
| `WS_ALBERT_TOGGLE_NAME` | `Albert Toggle` | Name shown in GNOME Settings |
| `WS_APP_RULES_USER_RULES_FILE` | `~/.config/app-rules/user-rules.json` | App rules file the installer writes and reads |
| `AWT_BINDING` | `<Super>t` | Tiling shortcut passed to the sibling installer |

Set them for one run by putting them before the command, for example
`WS_ALBERT_TOGGLE_BINDING='super+space' bash install.sh --reconfigure albert`.
Menu handoff, build and log variables are in the
[installer reference](docs/installer.md#advanced-environment-variables).

### GSettings changed by the installer

This project's own extensions have no settings schema. The installer writes these
existing GNOME settings:

| Setting | Written by |
| --- | --- |
| `org.gnome.shell enabled-extensions` | Every extension component; other entries are kept |
| `org.gnome.shell.extensions.auto-move-windows application-list` | `auto_move_windows`, as `app.desktop:workspace` |
| `org.gnome.shell.extensions.monitor-window-hotkeys send-mode-workspace-bindings` | `workspace_send_mode` |
| `org.gnome.shell.extensions.monitor-window-hotkeys send-active-window-to-workspace-1` to `-8` | `workspace_send_mode` |
| `…/media-keys/custom-keybindings/albert-aring/` (`name`, `command`, `binding`) | `albert` |

## GNOME workspace rules and navigation FAQ

### Which component adds the numbered workspace popup?

`workspace_popup`. Run `bash install.sh --select workspace_popup` as the GNOME desktop user, then `bash install.sh --detect` to check it.

### Where are rules for per-app placement stored?

In `~/.config/app-rules/user-rules.json`. The rule manager keeps monitor rules when you update only workspace or sticky-window settings. The extension also has [built-in rules](docs/app-rules.md#built-in-app-rules) for a few apps, such as Cursor and OBS Studio.

### Does this repo choose my numbered workspace-switch shortcuts?

No. [Ubuntu Hotkeys Setup](https://github.com/mikaeltorni/linux_hotkey_setup) owns the numbered switch and move bindings. This repository owns the popup, app rules and send-mode keys.

### How do I inspect the saved sticky-app selection?

Run `bash install.sh --list-selected-sticky-apps`. Sticky apps stay visible on every workspace. Use `--list-selected-app-workspaces` or `--list-selected-app-monitors` for the other rules.

### How do I configure workspace targeting for Super+U?

Install Linux Monitor & Window Hotkeys, then run `bash install.sh --select workspace_send_mode`. To change the keys, follow [the mapping steps](#configure-extension-workspace-mappings).

### Why does an extension not work after installation?

GNOME loads new extension code only when the shell starts. Follow the [activation steps](#quick-start). If it still fails, run `bash install.sh --detect` to see whether its files are installed.

### Why did the installer skip a component?

It prints the reason. For missing packages, run the `sudo` command it shows and install that component again. For a missing helper program, install Rust 1.75+, Docker or Podman first. Automatic tiling needs its [own repository](https://github.com/mikaeltorni/linux_automatic_window_tiling) next to this one. The full record is in `.log/install.log` in this checkout.

If a container build or file copy fails, the previous executable stays in `dist/`. Fix the error and rerun `bash scripts/build_wss_tools.sh --print`. The builder can reuse a current executable from `target/release/` only when Cargo, Docker and Podman are all unavailable.

## Related Linux desktop projects

| Project | Needed? | What it adds |
| --- | --- | --- |
| [Linux Monitor & Window Hotkeys](https://github.com/mikaeltorni/linux_monitor_window_hotkeys) | Required for `workspace_send_mode` | The extension that moves windows between workspaces |
| [Linux Automatic Window Tiling](https://github.com/mikaeltorni/linux_automatic_window_tiling) | Required for `automatic_window_tiling` | Tiles windows of the same app |
| [Ubuntu Hotkeys Setup](https://github.com/mikaeltorni/linux_hotkey_setup) | Optional | Workspace switch and move shortcuts |
| [Linux Task Workspaces](https://github.com/mikaeltorni/linux_task_workspaces) | Optional | Saves and restores windows and tmux sessions |

## Development and license

The [installer reference](docs/installer.md#run-tests) explains how to run the tests. Report problems in [issues](https://github.com/mikaeltorni/linux_workspaces_setup/issues).

Linux Workspaces Setup uses the [MIT license](LICENSE.md). It is provided as is, without warranty; read the [disclaimer](docs/disclaimer.md).
