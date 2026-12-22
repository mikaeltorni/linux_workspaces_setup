#!/usr/bin/env bash
# auto_move_windows.sh - auto-move-windows extension installation and app placement.
#
# Sourced by workspace_setup.sh, which defines the environment and shared helpers.

find_desktop_entry() {
  local candidate path
  for candidate in "$@"; do
    for path in \
      "$TARGET_HOME/.local/share/applications/$candidate" \
      "/usr/local/share/applications/$candidate" \
      "/usr/share/applications/$candidate" \
      "/var/lib/snapd/desktop/applications/$candidate"; do
      [ -f "$path" ] && printf '%s\n' "$candidate" && return 0
    done
  done
  return 1
}

first_existing_desktop() {
  find_desktop_entry "$@" || true
}

# auto_move_windows_pin_sha BRANCH - print the pinned immutable commit SHA for a
#   gnome-<major> branch of GNOME/gnome-shell-extensions, or fail when the branch
#   has no pin. Pins come from `git ls-remote` of the upstream repo and must not
#   track the mutable branch tip.
#   Args: $1 - branch name (gnome-<major>). Returns: 0 and prints the 40-char SHA,
#   or 1 when the branch is not pinned.
auto_move_windows_pin_sha() {
  case "$1" in
    gnome-42) printf '%s\n' 69b2b703baddf67aa69c5cfdd58bb5909dbbcdce ;;
    gnome-43) printf '%s\n' 497d175ae928eda113f067fb0299456f1663a352 ;;
    gnome-44) printf '%s\n' b5039ce277920f88087ca1b1ff212e9529efa3b5 ;;
    gnome-45) printf '%s\n' b02e43d84cf7a1956d2d8cc77079a64cddef4d40 ;;
    gnome-46) printf '%s\n' 1b28db1283e60a2265a42087cfeb162d66705e1f ;;
    gnome-47) printf '%s\n' aa8c38a1d1b3ad61ba49ffe80becb55b7f1345c7 ;;
    gnome-48) printf '%s\n' 778c4846ce424c125bf8a2596d7fa8116892287f ;;
    gnome-49) printf '%s\n' 6e4e4e39fcd0d17c59f0e2ea8fab6d5fda378354 ;;
    *) return 1 ;;
  esac
}

install_auto_move_windows_extension() {
  local ext_id="auto-move-windows@gnome-shell-extensions.gcampax.github.com"
  local ext_dir="$TARGET_HOME/.local/share/gnome-shell/extensions/$ext_id"
  local system_ext_dir="/usr/share/gnome-shell/extensions/$ext_id"
  if { [ -d "$ext_dir" ] && [ -f "$ext_dir/metadata.json" ]; } \
     || { [ -d "$system_ext_dir" ] && [ -f "$system_ext_dir/metadata.json" ]; }; then
    return 0
  fi
  # Prefer the packaged extension when it exists.
  if is_root && apt-cache show gnome-shell-extension-auto-move-windows >/dev/null 2>&1; then
    apt_install gnome-shell-extension-auto-move-windows || true
    { [ -d "$system_ext_dir" ] || [ -d "$ext_dir" ]; } && return 0
  fi
  # Ubuntu 24.04 has no separate apt package, so fall back to building it from the
  # matching gnome-shell-extensions branch (moved here from the taskbar repo so
  # workspaces_setup, the owner, can fully provision the extension on its own).
  local shell_major branch tmpdir src repo pin_sha head
  shell_major="$(run_as_target gnome-shell --version 2>/dev/null | grep -oE '[0-9]+' | head -n1 || true)"
  shell_major="${shell_major:-46}"
  branch="gnome-${shell_major}"
  # Fail closed: only pinned branches may be cloned; a mutable branch tip is
  # never accepted for auto-move-windows.
  if ! pin_sha="$(auto_move_windows_pin_sha "$branch")"; then
    msg "ERROR: no pinned commit for auto-move-windows branch '$branch'; refusing to clone a mutable ref"
    return 1
  fi
  apt_install git
  tmpdir="$(mktemp -d)"
  for repo in \
    "${WS_AUTO_MOVE_WINDOWS_GIT_URL:-https://gitlab.gnome.org/GNOME/gnome-shell-extensions.git}" \
    "https://github.com/GNOME/gnome-shell-extensions.git"; do
    rm -rf "$tmpdir/gse"
    # Clone the full branch (so the pinned ancestor commit is present), then
    # detach exactly onto the pinned SHA and verify HEAD matches it.
    if git clone --single-branch --branch "$branch" "$repo" "$tmpdir/gse" 2>/dev/null \
       && git -C "$tmpdir/gse" checkout --detach "$pin_sha" 2>/dev/null \
       && head="$(git -C "$tmpdir/gse" rev-parse HEAD 2>/dev/null)" \
       && [ "$head" = "$pin_sha" ]; then
      src="$tmpdir/gse/extensions/auto-move-windows"
      if [ -d "$src" ]; then
        run_as_target mkdir -p "$(dirname "$ext_dir")"
        run_as_target rm -rf "$ext_dir"
        run_as_target cp -a "$src" "$ext_dir"
        if [ ! -f "$ext_dir/metadata.json" ] && [ -f "$ext_dir/metadata.json.in" ]; then
          local metadata
          metadata="$(sed \
            -e "s|@extension_id@|auto-move-windows|g" \
            -e "s|@uuid@|$ext_id|g" \
            -e 's|@gschemaname@|org.gnome.shell.extensions.auto-move-windows|g' \
            -e 's|@gettext_domain@|gnome-shell-extensions|g' \
            -e "s|@shell_current@|$shell_major|g" \
            -e 's|@url@|https://gitlab.gnome.org/GNOME/gnome-shell-extensions|g' \
            "$ext_dir/metadata.json.in")"
          printf '%s\n' "$metadata" | run_as_target tee "$ext_dir/metadata.json" >/dev/null
        fi
        if [ -f "$ext_dir/org.gnome.shell.extensions.auto-move-windows.gschema.xml" ]; then
          run_as_target mkdir -p "$ext_dir/schemas"
          run_as_target cp "$ext_dir/org.gnome.shell.extensions.auto-move-windows.gschema.xml" "$ext_dir/schemas/"
          run_as_target glib-compile-schemas "$ext_dir/schemas"
        fi
        run_as_target chown -R "$TARGET_USER:$TARGET_USER" "$ext_dir" 2>/dev/null || true
        rm -rf "$tmpdir"
        return 0
      fi
    fi
  done
  rm -rf "$tmpdir"
  { [ -d "$ext_dir" ] || [ -d "$system_ext_dir" ]; }
}

configure_auto_move_windows() {
  msg "Configuring auto-move-windows where available"
  local ext_id="auto-move-windows@gnome-shell-extensions.gcampax.github.com"
  if ! install_auto_move_windows_extension; then
    msg "auto-move-windows is unavailable; app-rules@local handles workspace placement."
    return 0
  fi
  enable_shell_extension "$ext_id"
  if [ -f "$TARGET_HOME/.local/share/gnome-shell/extensions/$ext_id/schemas/gschemas.compiled" ]; then
    export GSETTINGS_SCHEMA_DIR="$TARGET_HOME/.local/share/gnome-shell/extensions/$ext_id/schemas"
  fi
  gsettings_key_exists org.gnome.shell.extensions.auto-move-windows application-list || return 0
  if [[ ${WS_MANAGED_APP_WORKSPACES+x} ]]; then
    local group candidate workspace resolved number
    local -a managed_groups=() selected_groups=() candidates=()
    IFS=';' read -r -a managed_groups <<< "${WS_MANAGED_APP_WORKSPACES:-}"
    for group in "${managed_groups[@]}"; do
      for candidate in ${group//|/ }; do
        for number in {1..9}; do
          remove_gsettings_list org.gnome.shell.extensions.auto-move-windows application-list "${candidate}:${number}"
        done
      done
    done
    IFS=';' read -r -a selected_groups <<< "${WS_SELECTED_APP_WORKSPACES:-}"
    for group in "${selected_groups[@]}"; do
      workspace="${group##*=}"
      group="${group%=*}"
      [[ "$workspace" =~ ^[1-9]$ ]] || continue
      IFS='|' read -r -a candidates <<< "$group"
      resolved="$(first_existing_desktop "${candidates[@]}")"
      [[ -n "$resolved" ]] && append_gsettings_list org.gnome.shell.extensions.auto-move-windows application-list "${resolved}:${workspace}"
    done
  else
    # Standalone runs do not receive the master menu's managed-selection
    # handoff. Preserve the built-in app-rules placement for GitKraken and
    # SmartGit here so either installer entry point puts both Git clients on
    # visible workspace 3. Auto Move Windows stores the same one-based number
    # shown in its preferences and converts it to a zero-based index itself.
    local gitkraken_desktop smartgit_desktop visible_workspace=3
    gitkraken_desktop="$(first_existing_desktop gitkraken.desktop gitkraken_gitkraken.desktop)"
    [[ -n "$gitkraken_desktop" ]] && append_gsettings_list org.gnome.shell.extensions.auto-move-windows application-list "${gitkraken_desktop}:${visible_workspace}"
    smartgit_desktop="$(first_existing_desktop smartgit.desktop)"
    [[ -n "$smartgit_desktop" ]] && append_gsettings_list org.gnome.shell.extensions.auto-move-windows application-list "${smartgit_desktop}:${visible_workspace}"
  fi

  # Give Auto Move Windows the PWA IDs so it places Monkeytype as soon as its
  # app is created. app-rules remains the fallback and handles its monitor pin.
  local monkeytype_id number
  for monkeytype_id in \
    monkeytype.desktop \
    chrome-picebhhlijnlefeleilfbanaghjlkkna-Default.desktop; do
    for number in {1..9}; do
      remove_gsettings_list org.gnome.shell.extensions.auto-move-windows application-list "${monkeytype_id}:${number}"
    done
    append_gsettings_list org.gnome.shell.extensions.auto-move-windows application-list "${monkeytype_id}:7"
  done
}
