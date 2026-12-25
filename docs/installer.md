# Linux Workspaces Setup: installer and development reference

[Back to the README](../README.md)

## Repository dependencies

This repository installs and runs **standalone**; sibling repositories only
enhance it and never block installation when absent.

- **Installer support:** the maintained MIT library is included in
  `.installer-support/`, with its license and verifiable source manifest.
  Framework discovery works offline without a private checkout or credentials.
- **Delegated install (optional):** when it sits beside it, this installer also
  installs
  [`linux_automatic_window_tiling`](https://github.com/mikaeltorni/linux_automatic_window_tiling)
  (with the chosen accelerator). If that checkout is missing, the tiling action
  is skipped — the rest of the workspace setup still installs.

[Ubuntu Hotkeys Setup](https://github.com/mikaeltorni/linux_hotkey_setup) manages screenshot and numbered switch shortcuts. [Linux Monitor & Window Hotkeys](https://github.com/mikaeltorni/linux_monitor_window_hotkeys) provides the send-mode extension.

## Ownership map

- Owned solely by `linux_hotkey_setup`: screenshot and numbered workspace switch/move shortcuts plus the pointer-driven window-placement tiler. This repository never installs a second input grabber.
- Sole owner of the app-rules GNOME Shell extension that assigns apps to workspaces, sticky windows, or a fixed display monitor. The master installer's `[p]` menu action writes additional rules to `~/.config/app-rules/user-rules.json` (queried back with `install.sh --list-selected-sticky-apps`); Spotify and Discord remain installation-default sticky rules even when that file exists.
- The master installer's `[m]` menu action writes per-application monitor rules into the same file (queried back with `install.sh --list-selected-app-monitors`), so an application opens on the chosen display on every reboot. Both dimensions are merged by the native `app-rules-rules` helper (`src/app_rules.rs`): a run that manages only one of them preserves the other's rules instead of overwriting the file.
- From `linux_taskbar_monitor`: Window Rules/Workspace rules behavior and Auto-move-windows workspace placement configuration. The Ubuntu taskbar repository keeps the resource monitor/taskbar UI pieces only.
- Kept separate but invoked by this repo: automatic same-application window tiling in `linux_automatic_window_tiling`.

## Extensions deployed

| UUID | Source | Install path (all under `~/.local/share/gnome-shell/extensions/`) |
|---|---|---|
| `app-rules@local` | bundled in `configs/gnome-extensions/app-rules@local/` | `app-rules@local/` |
| `workspace-number-indicator@local` | copied from `configs/gnome-extensions` (numbered workspace popup) | `workspace-number-indicator@local/` |
| `auto-move-windows@gnome-shell-extensions.gcampax.github.com` | APT package when run as root, else a pinned-SHA clone of upstream gnome-shell-extensions (pins for GNOME 42–49) with compiled schema | `auto-move-windows@…/` |

All UUIDs are appended to `org.gnome.shell enabled-extensions`.

The Albert toggle is a GNOME custom keybinding at
`/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/albert-aring/`
with keys `name` (`WS_ALBERT_TOGGLE_NAME`, default `Albert Toggle`), `command`
(`WS_ALBERT_TOGGLE_COMMAND`, default `albert toggle`), and `binding`
(`WS_ALBERT_TOGGLE_BINDING`, default `aring` — the Å key).

## Helper commands and queries

- `app-rules-rules` (native, `~/.local/bin/`): `write|list-sticky|list-monitors
  --file PATH [--sticky …] [--monitors …] [--monitor-layout …]
  [--managed-sticky] [--managed-monitors] [--legacy-defaults …]` — merges
  workspace/monitor/sticky rules into `user-rules.json` without overwriting the
  other dimension.
- `wss-tools append|remove <value>` (WS_CURRENT env) — edit gsettings string arrays. Fails without output when WS_CURRENT is not a readable list, so the installer leaves the key unchanged and reports the component as failed.
- Installer queries: `--list-selected-app-workspaces`, `--list-selected-sticky-apps`,
  `--list-selected-app-monitors` (master-menu handoff via `WS_SELECTED_*` /
  `WS_MANAGED_*` variables).
- `AWT_BINDING` (default `<Super>t`) delegates the tiling
  binding to the sibling `linux_automatic_window_tiling` installer.
- Shortcut config: set `WS_BINDING_CONFIG` to your file. Without it, the installer
  looks only for `configs/workspace-bindings.conf` in this checkout.
- `xmousepasteblock.service` (X11 primary-paste blocker) is installed by the
  `primary_paste_block` component from a pinned upstream commit
  (`c4ee870d…`) into `~/.local/bin/xmousepasteblock`.

## Advanced environment variables

The [README](../README.md#environment-variables) lists the settings most people need.
These are for packaging, the mt_stack menu and development.

| Variable | Default | What it does |
| --- | --- | --- |
| `WS_APP_RULES_TARGET_BIN` | `~/.local/bin/app-rules-rules` | Installed path of the app-rules helper |
| `WS_APP_RULES_BIN` / `WS_BIN` | built into `dist/` | Prebuilt `app-rules-rules` and `wss-tools` helpers to use instead |
| `WS_SELECTED_STICKY_APPS` / `WS_SELECTED_APP_WORKSPACES` / `WS_SELECTED_APP_MONITORS` | unset | App selections handed over by the mt_stack menu |
| `WS_MANAGED_STICKY_APPS` / `WS_MANAGED_APP_WORKSPACES` / `WS_MANAGED_APP_MONITORS` | unset | Which app settings the menu owns in this run |
| `WS_AUTO_MOVE_WINDOWS_GIT_URL` | GNOME's `gnome-shell-extensions` repository | Clone URL for Auto Move Windows |
| `WS_RUST_IMAGE` | `rust:1.99.1-bookworm` | Container image used to build when Cargo is missing |
| `WS_LOG_DIR` / `WS_LOG_FILE` | repo `.log/` / `$WS_LOG_DIR/install.log` | Log locations |
| `ISC_LOG_DIR` / `ISC_LOG_NAME` | `.log` in this checkout / `installer_components.log` | Folder and file name of the shared installer menu's log |
| `ISC_LOG_LEVEL` | `debug` | Least important message in that log: `verbose`, `debug`, `info`, `warn` or `error` |
| `AWT_DIR` | `../linux_automatic_window_tiling` | Checkout used by the tiling component |
| `MWH_EXTENSION_ID` | `monitor-window-hotkeys@local` | Extension that receives the send-mode keys |

`WS_CONFIG_DIR` (default: repository `configs/`), `WS_DIR` and `WS_LIB_DIR` are
internal paths. `install.sh` always sets `WS_CONFIG_DIR` itself, so use
`WS_BINDING_CONFIG` to point at another shortcut file. `WS_CURRENT` passes an
existing settings list to `wss-tools`. Test-only names are `WS_FIXTURE_*`,
`WS_PYTHON_SENTINEL` and `WS_SUPER_ARROW_MOVE_BINDINGS`.
`WORKSPACE_SWITCH_<n>` and `WORKSPACE_MOVE_MODIFIER` are fields in the
`linux-hotkey-setup` config file, not environment variables.

## Installer commands

Run these commands from this checkout. The component IDs printed by discovery
are the same IDs used by the terminal menu and programmatic actions.

| Command | Behavior |
| --- | --- |
| `bash install.sh` | Open component selection on a terminal; use the default/config selection otherwise. |
| `bash install.sh --help` | Show accepted options (`-h` is equivalent). |
| `bash install.sh --list-components` | Print component IDs, labels and defaults. |
| `bash install.sh --default` | Apply default-on components. |
| `bash install.sh --all` | Apply every component. |
| `bash install.sh --select ID,...` | Apply exactly the named components. |
| `bash install.sh --reconfigure ID,...` | Reapply those components through the same install operations. |
| `bash install.sh --uninstall ID,...` | Run the selected removal operations. |
| `bash install.sh --detect` | Print `ID<TAB>installed` or `ID<TAB>absent`. |
| `bash install.sh --export-selection` | Print selection JSON without applying it. |

The shared interface also accepts `--config NAME` (an installation JSON name
or path) and `--auth` (explicit permission for authenticated component actions).
`--config=NAME`, `--select=ID,...`, `--reconfigure=ID,...`,
`--uninstall=ID,...` and `--configure-component=ID` are equivalent forms.
Advanced discovery is available through `--list-configurable-components`,
`--list-select-configure-components` and `--list-component-config-values`;
`--configure-component ID` opens an available nested screen. Atomic owners
return empty advanced listings and reject unavailable nested configuration.

Explicit `--select ""` selects no optional components; a defined mandatory core
or installation preflight still runs. `--uninstall ""` is a no-op. Unknown or
duplicate IDs, missing operands and conflicting modes reject before component
installation/removal. Help, discovery, detection and export perform no installation.
Cancelling the component menu performs no install/removal. Configuration screens
may save their own settings when explicitly accepted.

The shared terminal screen uses arrows to move, Space to toggle, Enter to
apply and `q`/Escape to cancel; installed components support `u` for removal.
A right-arrow detail action appears where the owner provides configuration.
Removal-only selections skip core installation.

The licensed `.installer-support/` package is generated by
`linux_installation_scripts_functions`; `manifest.json` records provenance and
SHA-256 hashes, and `LICENSE.md` retains the MIT grant. It is a shared library
subset, not an application checkout. The default bootstrap requires no private
download or sibling repository. Explicit `ISC_COMPONENT_LIB_DIR` /
`ISC_FUNCTIONS_DIR` overrides remain available for development and the old setup
chain. Regenerate support from its owner rather than editing copies. Bash and
Python 3 are needed for this library; project build/runtime requirements above
still apply.

The read-only app-rule queries print the saved choices:

```bash
bash install.sh --list-selected-app-workspaces
bash install.sh --list-selected-sticky-apps
bash install.sh --list-selected-app-monitors
```

In the menu, `a` and `n` select all or none, and `r` reconfigures every installed
component.

## Primary paste blocker

Select the X11 primary paste blocker with
`bash install.sh --select primary_paste_block`. The installer reuses an
executable already in `~/.local/bin/xmousepasteblock` or builds the pinned source
as the desktop user. On Ubuntu the build requires `git`, `make`, `gcc`,
`pkg-config`, `libev-dev`, `libx11-dev`, and `libxi-dev`.
[XMousePasteBlock upstream](https://github.com/milaq/XMousePasteBlock)

If packages are missing in a user-mode install, the installer reports the
package command and defers the component. Re-run the selection once the
packages are installed. Removing the component disables and removes its user
service and keeps the executable.

## What uninstalling removes

Uninstall one or more components with
`bash install.sh --uninstall ID,...`. It needs no `sudo`.

| Component | Removed or reset | Kept |
| --- | --- | --- |
| `workspace_popup` | The popup extension | - |
| `app_rules` | The app rules extension | `~/.config/app-rules/user-rules.json` and `~/.local/bin/app-rules-rules` |
| `auto_move_windows` | The whole list of apps and workspaces, including entries you added yourself | The Auto Move Windows extension |
| `workspace_send_mode` | Send-mode keys return to their defaults | Linux Monitor & Window Hotkeys |
| `automatic_window_tiling` | Tiling shortcut, per-app widths and portrait stacking | The tiling checkout and its `kitty_tile_gap` setting |
| `albert` | The shortcut | Albert itself |
| `primary_paste_block` | The background service | `~/.local/bin/xmousepasteblock` |

Uninstalling tiling from here only works when its checkout is at
`~/projects/linux_automatic_window_tiling`. If it is anywhere else, run
`bash install.sh --uninstall keybinding,per_app_widths,portrait_stacking,kitty_tile_gap`
in that checkout instead. Running it there also clears the Kitty gap setting. Delete the kept files yourself if you no longer want them; your
app rules cannot be recovered afterwards.

## How installed components are detected

Detection
uses a live check where deterministic and otherwise an install receipt under
`${XDG_STATE_HOME:-~/.local/state}/isc/receipts/`; a component without a reversal
step simply clears that receipt on uninstall.

## Deployment notes

Run `bash install.sh` as the desktop user for standalone setup. The master chain
invokes this repository after cloning its siblings. Keep
`../linux_automatic_window_tiling` nearby because this repo delegates automatic
tiling activation to that installer with `<Super>t`. User-level settings apply
in the running session; package steps are skipped in user mode.

The Ctrl+Back/window-placement service is installed only by
`linux_hotkey_setup`. On upgrade this installer removes its obsolete
`ctrl-back-window-tiler.service`, preventing two repositories from competing
for the same physical pointer.

## Run tests

```bash
bash -n install.sh; for f in lib/*.sh; do bash -n "$f"; done
cargo test
bash tests/test_build_target_dir.sh
python3 -m pytest tests
```
