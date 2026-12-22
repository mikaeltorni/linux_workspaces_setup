#!/usr/bin/env bash
# app_rules_setup.sh - app-rules extension deployment and its user rules file.
#
# Sourced by workspace_setup.sh, which defines the environment and shared helpers.

# Installer-owned dynamic rule file read by app-rules@local at enable time.
# The master menu's [p] (persistent on all workspaces) and [m] (fixed display
# monitor) selections are serialized here; while it does not exist the extension
# keeps its built-in legacy sticky fallback (Spotify + Discord), so clean
# installs behave as before.
WS_APP_RULES_USER_RULES_FILE="${WS_APP_RULES_USER_RULES_FILE:-$TARGET_HOME/.config/app-rules/user-rules.json}"

# app_rules_monitor_layout - Print the current display layout as the TSV rows
# the native app-rule helper records alongside each monitor rule (connector + logical
# geometry), so a rule keeps pointing at the same physical screen even if Mutter
# renumbers its monitors later.
#
# Uses the framework's shared isc_list_monitors when available. Detection
# failure is not fatal: rules are then stored with the monitor number alone.
#
# Returns: 0 always; prints nothing when the layout cannot be detected.
app_rules_monitor_layout() {
  declare -F isc_list_monitors >/dev/null 2>&1 || return 0
  isc_list_monitors || true
}

# write_app_rules_user_rules - Serialize the master [p] and [m] selections to
# the app-rules user-rules file.
#
# Reads WS_SELECTED_STICKY_APPS (semicolon-separated groups of pipe-separated
# .desktop candidates for the same app) and WS_SELECTED_APP_MONITORS (the same
# groups as "group=monitor_number"). Each dimension is rewritten only when the
# master exported its WS_MANAGED_* marker for this run; the other one is preserved
# from the existing file, so configuring one feature never drops the other.
# A standalone run that manages neither leaves the file untouched. Writing an
# empty sticky list is meaningful: it suppresses the extension's built-in sticky
# fallback once the menu becomes the authority.
#
# Parameters: none; reads managed selections from the installer environment.
# Returns: zero (skipped, written, or degraded to a warning).
write_app_rules_user_rules() {
  local -a flags=()
  [[ ${WS_MANAGED_STICKY_APPS+x} ]] && flags+=(--managed-sticky)
  [[ ${WS_MANAGED_APP_MONITORS+x} ]] && flags+=(--managed-monitors)
  if [ "${#flags[@]}" -eq 0 ]; then
    log_debug "write_app_rules_user_rules: no managed selection exported; keeping existing rules"
    return 0
  fi
  if ! install_app_rules_bin; then
    log_line WARN "native app-rule helper unavailable; keeping existing rules"
    return 0
  fi
  msg "Writing app-rules application rules (all-workspaces + monitor placement)"
  local summary
  if ! summary="$(run_as_target "$WS_APP_RULES_TARGET_BIN" \
      --file "$WS_APP_RULES_USER_RULES_FILE" write \
      --sticky "${WS_SELECTED_STICKY_APPS:-}" \
      --monitors "${WS_SELECTED_APP_MONITORS:-}" \
      --monitor-layout "$(app_rules_monitor_layout)" \
      "${flags[@]}" 2>&1)"; then
    log_line WARN "failed to write $WS_APP_RULES_USER_RULES_FILE: $summary"
    return 0
  fi
  log_line INFO "wrote $WS_APP_RULES_USER_RULES_FILE — $summary"
}

# write_app_rules_sticky_rules - Backwards-compatible alias kept for callers
# (and repository tests) that predate monitor placement rules.
write_app_rules_sticky_rules() { write_app_rules_user_rules; }

configure_app_rules_extension() {
  msg "Deploying app-rules@local GNOME Shell extension"
  local ext_src="$WS_CONFIG_DIR/gnome-extensions/app-rules@local"
  local ext_dst="$TARGET_HOME/.local/share/gnome-shell/extensions/app-rules@local"

  write_app_rules_user_rules

  if [ ! -d "$ext_src" ]; then
    msg "app-rules source not found at $ext_src; skipping."
    return 0
  fi

  run_as_target mkdir -p "$ext_dst"
  cp -a "$ext_src/." "$ext_dst/"
  if is_root; then
    chown -R "$TARGET_USER:$TARGET_USER" "$ext_dst"
  fi
  enable_shell_extension app-rules@local
}
