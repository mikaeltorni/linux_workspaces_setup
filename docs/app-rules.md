# Linux Workspaces Setup: GNOME app rules reference

[Back to the README](../README.md)

The `app_rules` component installs the `app-rules@local` extension, which places
application windows on chosen workspaces and monitors. The `auto_move_windows`
component adds the upstream Auto Move Windows extension for workspace placement.

## Built-in app rules

`app-rules@local` reads `~/.config/app-rules/user-rules.json` (installer-owned;
override with `WS_APP_RULES_USER_RULES_FILE`) and ships these built-in rules:

| App | Workspace | Monitor |
|---|---|---|
| Cursor (`cursor.desktop`) | 1 | primary |
| GitKraken | 3 | 2 |
| SmartGit | 3 | 3 |
| MonkeyType (+ its Chrome PWA) | 7 | 2 |
| ChatGPT (`chatgpt.desktop`) | 1 | — |
| OBS Studio | 8 | — |

Until `user-rules.json` exists, Spotify and Discord fall back to legacy
sticky rules.

`auto-move-windows` gets `org.gnome.shell.extensions.auto-move-windows
application-list` entries `desktop:id:N` in standalone mode (GitKraken/SmartGit →
3, MonkeyType + PWA → 7); the master menu's selections take precedence.

## How app rules place windows

App rules are owned solely by this repository. Monitor numbers are 1-based;
saved screen geometry takes precedence over numeric indexes after renumbering.
Window creation waits for mapping and app identity for up to fifteen seconds,
and cancels pending work when a window closes or the extension is disabled.
Run the desktop-free regression suite with `node --test tests/test_app_rules.mjs`.
After deployment, GSettings changes apply live. Extension code takes effect
after the session-specific activation described above; the installer does not
restart GNOME Shell.

Monkeytype opens on workspace 7 on monitor 2 (the primary display), including
its Chrome PWA instance. Auto Move Windows pins both `monkeytype.desktop` and
the Chrome PWA app ID `chrome-picebhhlijnlefeleilfbanaghjlkkna-Default.desktop`
to workspace 7 as the app window is created. The app-rules fallback also
handles Chrome windows that report skip-taskbar (role=pop-up)
and waits for the `crx_*` window-class instance instead of treating
`google-chrome.desktop` as a finished non-match. Chrome windows whose title
contains Monkeytype are matched the same way. It retries the monitor move until
the window is safe to move, and still pins the window to workspace 7 while that
move is pending. Spotify and Discord stay on
all workspaces by desktop id or wm class (`spotify` / `discord`), including
snap ids and skip-taskbar Electron windows. Initialized windows hidden on other
workspaces may be placed; unmapped windows on the current workspace still wait
for mapping. Monitor moves precede workspace moves, and closed windows cancel
pending placement.

Cursor defaults to the primary monitor. Its window class identifies startup
windows before the desktop ID arrives, while saved user monitor rules retain
precedence and do not gain an unwanted workspace assignment.

SmartGit uses its startup window class when its desktop ID is delayed, and
opens on monitor 3 at workspace 3. The monitor move happens before the workspace
change can hide its actor.

Programmatic app-rule placement preserves an existing all-workspaces preference,
even for monitor-only rules and when a workspace move fails. Explicit sticky
rules are reapplied after placement; failures are reported in the Shell journal.
