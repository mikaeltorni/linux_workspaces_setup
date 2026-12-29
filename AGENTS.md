# linux_workspaces_setup AGENTS

This repository owns Ubuntu/GNOME workspace behavior and hotkeys split from the orchestration chain:

- Albert launcher keybindings and workspace-related extension behavior;
- monitor/window tiling GNOME Shell extension deployment plus conflict cleanup for Super+Up/Down tile bindings;
- workspace-side configuration consumed by the window-tiling extension;
- the xmousepasteblock primary-clipboard-lock user service (middle-click paste block);
- numbered-workspace popup GNOME Shell extension;
- app-rules workspace/sticky rules extension owned from the old configuration setup repository; and
- auto-move-windows placement where it is available, with app-rules as fallback.

Screenshot shortcuts and numbered workspace switch/move accelerators are owned
by `linux_hotkey_setup`, where each accelerator is configured individually.
The pointer-driven window-placement tiler is also owned solely by
`linux_hotkey_setup`; this repository must not install a second input grabber.
Do not move the remaining behaviors into `linux_hotkey_setup`,
`linux_configuration_setup`, or `linux_taskbar_monitor`
unless ownership moves again. When changing installed desktop behavior, test
the affected repo and deploy this repo's installer when a GNOME session is
available; follow the `linux-configuration` skill for extension activation
(X11 in-place reload, or manual logout/login on Wayland).

## Installer performance

On targeted updates, reuse prerequisites only after their owner's detection
check confirms they are current. For missing, stale or uncertain results,
run the relevant setup and verify again. Honor explicit updates and reinstalls.
Check workspace helpers without reinstalling another input grabber.

Group compatible Rust targets in one `cargo build --locked` per workspace
and profile. Show progress and lock waits on stderr. Measure link-time
optimization costs before changing release settings.

Check clean and repeated installs in isolation. For overlapping builds,
verify shared cache behavior and final artifacts. Simulate detection and
build failures to ensure stale outputs cannot signal success.
