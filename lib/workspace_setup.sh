#!/usr/bin/env bash
# workspace_setup.sh - Ubuntu GNOME workspace and window-hotkey setup helpers.
#
# The caller may set TARGET_USER, TARGET_HOME, SCRIPT_DIR, WS_CONFIG_DIR,
# RUNTIME_DIR, DISPLAY_VAL, USER_BUS, and SESSION_TYPE before sourcing.

: "${TARGET_USER:=${SUDO_USER:-$USER}}"
: "${TARGET_HOME:=$(getent passwd "$TARGET_USER" | cut -d: -f6)}"
WS_LIB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS_DIR="$(cd "$WS_LIB_DIR/.." && pwd)"
# shellcheck source=wss_bin.sh
source "$WS_LIB_DIR/wss_bin.sh"
source "$WS_LIB_DIR/app_rules_bin.sh"
WS_REPO_CONFIG_DIR="$WS_DIR/configs"
: "${SCRIPT_DIR:=$WS_DIR}"
: "${WS_CONFIG_DIR:=$WS_REPO_CONFIG_DIR}"
: "${RUNTIME_DIR:=/run/user/$(id -u "$TARGET_USER")}"
: "${DISPLAY_VAL:=${DISPLAY:-:0}}"
: "${USER_BUS:=unix:path=${RUNTIME_DIR}/bus}"
: "${SESSION_TYPE:=${XDG_SESSION_TYPE:-unknown}}"
: "${APT_UPDATED:=0}"
: "${WS_COUNT:=8}"
# The monitor-window-hotkeys@local extension is installed by the standalone
# linux_monitor_window_hotkeys repository; this repo only configures its send-mode
# key map, so it references the extension id (for the schema dir) but no longer
# ships or installs the extension source.
: "${MWH_EXTENSION_ID:=monitor-window-hotkeys@local}"
: "${AWT_DIR:=$SCRIPT_DIR/../linux_automatic_window_tiling}"
AWT_BINDING="${AWT_BINDING:-<Super>t}"

# Albert launcher toggle. The binding accepts both the friendly "super+z" form
# and GNOME's native "<Super>z" form; bare keysyms such as the default 'aring'
# (the Å key) pass through unchanged.
: "${WS_ALBERT_TOGGLE_BINDING:=aring}"
: "${WS_ALBERT_TOGGLE_COMMAND:=albert toggle}"
: "${WS_ALBERT_TOGGLE_NAME:=Albert Toggle}"

DEFAULT_WORKSPACE_SWITCH_BINDINGS=(
  "1:<Super>Z"
  "2:<Super>X"
  "3:<Super>C"
  "4:<Super>A"
  "5:<Super>Q"
  "6:<Super>W"
  "7:<Super>E"
  "8:<Super>R"
)
DEFAULT_WORKSPACE_MOVE_BINDINGS=(
  "1:<Super><Shift>Z"
  "2:<Super><Shift>X"
  "3:<Super><Shift>C"
  "4:<Super><Shift>A"
  "5:<Super><Shift>Q"
  "6:<Super><Shift>W"
  "7:<Super><Shift>E"
  "8:<Super><Shift>R"
)

# load_hotkey_workspace_binding_config - Import the hotkey repository's typed
# switch fields and shared move modifier so extension-only send actions stay in
# sync. Explicit WS_SWITCH/MOVE_BINDINGS values remain authoritative. The file is
# read once; environment fields override it, and its first entry per key wins.
#   Parameters: none.
#   Returns: 0; fills unset WS_SWITCH_BINDINGS and WS_MOVE_BINDINGS.
load_hotkey_workspace_binding_config() {
  declare -F isc_hotkey_add_modifier >/dev/null 2>&1 || return 0
  [[ -n "${WS_SWITCH_BINDINGS:-}" && -n "${WS_MOVE_BINDINGS:-}" ]] && return 0
  local config="${WS_HOTKEY_CONFIG:-$TARGET_HOME/.config/linux-hotkey-setup/workspace-hotkeys.conf}"
  local -A fields=([WORKSPACE_MOVE_MODIFIER]=Shift) seen=()
  local entry key line modifier index switch_value move_value switches="" moves=""
  for entry in "${DEFAULT_WORKSPACE_SWITCH_BINDINGS[@]}"; do
    fields["WORKSPACE_SWITCH_${entry%%:*}"]="${entry#*:}"
  done
  if [[ -f "$config" ]]; then
    while IFS= read -r line || [[ -n "$line" ]]; do
      line="${line%$'\r'}"
      key="${line%%=*}"
      [[ "$line" == *=* && "$key" == WORKSPACE_* && -z "${seen[$key]+x}" ]] || continue
      seen["$key"]=1
      fields["$key"]="${line#*=}"
    done <"$config"
  fi
  modifier="${WORKSPACE_MOVE_MODIFIER:-${fields[WORKSPACE_MOVE_MODIFIER]}}"
  for ((index = 1; index <= WS_COUNT; index++)); do
    key="WORKSPACE_SWITCH_${index}"
    switch_value="${!key:-${fields[$key]:-}}"
    [[ -n "$switch_value" ]] || continue
    switches+="${switches:+|}${index}:${switch_value}"
    [[ -z "${WS_MOVE_BINDINGS:-}" ]] || continue
    move_value="$(isc_hotkey_add_modifier "$switch_value" "$modifier" 2>/dev/null || true)"
    [[ -n "$move_value" ]] && moves+="${moves:+|}${index}:${move_value}"
  done
  : "${WS_SWITCH_BINDINGS:=$switches}" "${WS_MOVE_BINDINGS:=$moves}"
}

# Centralized installer log. Every repository-generated log lands under the
# repo-root .log/ directory (created on demand); messages are still echoed to
# the console so interactive runs and the master installer see live progress.
: "${WS_LOG_DIR:=$WS_DIR/.log}"
: "${WS_LOG_FILE:=$WS_LOG_DIR/install.log}"

# log_line LEVEL MESSAGE - append a timestamped record to the install log.
#   LEVEL:   severity tag (INFO, WARN, ERROR).
#   MESSAGE: text to record; never fails the install if the log is unwritable.
log_line() {
  local level="$1"
  shift
  mkdir -p "$WS_LOG_DIR" 2>/dev/null || return 0
  printf '%s %s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$level" "$*" \
    >>"$WS_LOG_FILE" 2>/dev/null || true
}

log_debug() {
  log_line DEBUG "$*"
}

log_warn() {
  log_line WARN "$*"
}

# msg MESSAGE - print a banner to the console and mirror it to the install log.
#   MESSAGE: human-readable progress text.
msg() {
  printf '\n==> %s\n' "$*"
  log_line INFO "$*"
}

# need_cmd, is_root, run_as_target, and the sudo-skip reporting are provided by
# the framework's installer_helpers.sh (loaded by install.sh via isc_load_helpers
# before this file). The custom msg() above is kept because it also mirrors to
# the install log, and apt_install below is kept because it batches via
# apt_update_once.

user_gsettings() {
  run_as_target gsettings "$@"
}

extension_gsettings() {
  local schema_dir="$TARGET_HOME/.local/share/gnome-shell/extensions/$MWH_EXTENSION_ID/schemas"
  if [ -d "$schema_dir" ]; then
    run_as_target gsettings --schemadir "$schema_dir" "$@"
  else
    run_as_target gsettings "$@"
  fi
}

join_as_gsettings_array() {
  local out="[" sep="" value escaped
  for value in "$@"; do
    [ -n "$value" ] || continue
    escaped="${value//\\/\\\\}"
    escaped="${escaped//\'/\\\'}"
    out+="${sep}'${escaped}'"
    sep=", "
  done
  out+="]"
  printf '%s\n' "$out"
}

set_extension_strv() {
  local key="$1"
  shift
  extension_gsettings set org.gnome.shell.extensions.monitor-window-hotkeys "$key" "$(join_as_gsettings_array "$@")"
}

gsettings_key_exists() {
  local schema="$1" key="$2"
  run_as_target gsettings list-keys "$schema" 2>/dev/null | grep -qx "$key"
}

append_gsettings_list() {
  local schema="$1" key="$2" value="$3" current new_value
  if ! current="$(user_gsettings get "$schema" "$key" 2>/dev/null)"; then
    log_warn "Could not read $schema $key; using an empty list before appending $value"
    current="[]"
  fi
  new_value="$(WS_CURRENT="$current" wss_bin append "$value")"
  log_debug "Setting $schema $key to $new_value"
  user_gsettings set "$schema" "$key" "$new_value"
}

remove_gsettings_list() {
  local schema="$1" key="$2" value="$3" current new_value
  if ! current="$(user_gsettings get "$schema" "$key" 2>/dev/null)"; then
    log_warn "Could not read $schema $key; using an empty list before removing $value"
    current="[]"
  fi
  new_value="$(WS_CURRENT="$current" wss_bin remove "$value")"
  log_debug "Setting $schema $key to $new_value"
  user_gsettings set "$schema" "$key" "$new_value"
}

parse_pipe_binding_entries() {
  local raw="$1" delimiter="$2" output_name="$3" default_name="$4"
  local -n output_ref="$output_name"
  local -n default_ref="$default_name"
  output_ref=()

  if [ -n "$raw" ]; then
    local old_ifs="$IFS"
    IFS="$delimiter"
    read -r -a output_ref <<< "$raw"
    IFS="$old_ifs"
  fi

  if [ "${#output_ref[@]}" -eq 0 ]; then
    output_ref=("${default_ref[@]}")
  fi
}

ensure_workspace_binding_arrays() {
  if ! declare -p WS_SWITCH_BINDINGS_ARRAY >/dev/null 2>&1; then
    parse_pipe_binding_entries "${WS_SWITCH_BINDINGS:-}" "|" WS_SWITCH_BINDINGS_ARRAY DEFAULT_WORKSPACE_SWITCH_BINDINGS
  fi
  if ! declare -p WS_MOVE_BINDINGS_ARRAY >/dev/null 2>&1; then
    parse_pipe_binding_entries "${WS_MOVE_BINDINGS:-}" "|" WS_MOVE_BINDINGS_ARRAY DEFAULT_WORKSPACE_MOVE_BINDINGS
  fi

  # Accept the friendly "super+z" form for every configured binding by
  # normalizing each array to GNOME's "<Super>z" form. Idempotent: values
  # already in angle-bracket form pass through unchanged.
  normalize_indexed_binding_list WS_SWITCH_BINDINGS_ARRAY
  normalize_indexed_binding_list WS_MOVE_BINDINGS_ARRAY
}

accelerator_with_control() {
  local accelerator="$1"
  if [[ "$accelerator" == *"<Control>"* ]] || [[ "$accelerator" == *"<Ctrl>"* ]]; then
    printf '%s\n' "$accelerator"
    return 0
  fi
  printf '<Control>%s\n' "$accelerator"
}

# normalize_accelerator ACCEL - convert a friendly "super+shift+z" style
# accelerator into GNOME's gsettings "<Super><Shift>z" form. Values already in
# the angle-bracket form (containing "<"), empty values, and bare keysyms with
# no "+" separator are returned unchanged, so this is safe to apply to any
# configured binding regardless of which form the user typed.
normalize_accelerator() {
  local accel="$1"
  if [ -z "$accel" ] || [[ "$accel" == *"<"* ]] || [[ "$accel" != *"+"* ]]; then
    printf '%s\n' "$accel"
    return 0
  fi
  local -a parts
  local old_ifs="$IFS"
  IFS='+' read -r -a parts <<< "$accel"
  IFS="$old_ifs"
  local out="" token i n="${#parts[@]}"
  for ((i = 0; i < n - 1; i++)); do
    token="${parts[i]}"
    case "${token,,}" in
      super|win|cmd) out+="<Super>" ;;
      meta) out+="<Meta>" ;;
      ctrl|control) out+="<Control>" ;;
      alt) out+="<Alt>" ;;
      shift) out+="<Shift>" ;;
      hyper) out+="<Hyper>" ;;
      *) out+="<${token^}>" ;;
    esac
  done
  printf '%s%s\n' "$out" "${parts[n-1]}"
}

# normalize_indexed_binding_list ARRAY_NAME - normalize the accelerator part of
# each "prefix:accelerator" entry in place (workspace switch/move/super-arrow
# maps), leaving the prefix untouched.
normalize_indexed_binding_list() {
  local -n _arr="$1"
  local i prefix rest
  for i in "${!_arr[@]}"; do
    [[ "${_arr[i]}" == *:* ]] || continue
    prefix="${_arr[i]%%:*}"
    rest="${_arr[i]#*:}"
    _arr[i]="${prefix}:$(normalize_accelerator "$rest")"
  done
}

configure_workspace_send_extension_bindings() {
  msg "Configuring workspace send-mode key map on monitor-window-hotkeys@local"
  load_hotkey_workspace_binding_config
  ensure_workspace_binding_arrays

  local send_mode_entries=() no_switch_entries=() entry idx binding
  for entry in "${WS_SWITCH_BINDINGS_ARRAY[@]}"; do
    idx="${entry%%:*}"
    binding="${entry#*:}"
    send_mode_entries+=("$idx:$binding")
  done
  for entry in "${WS_MOVE_BINDINGS_ARRAY[@]}"; do
    idx="${entry%%:*}"
    binding="${entry#*:}"
    no_switch_entries+=("$idx:$(accelerator_with_control "$binding")")
  done

  set_extension_strv send-mode-workspace-bindings "${send_mode_entries[@]}" || true
  for entry in "${no_switch_entries[@]}"; do
    idx="${entry%%:*}"
    binding="${entry#*:}"
    set_extension_strv "send-active-window-to-workspace-${idx}" "$binding" || true
  done
}

enable_shell_extension() {
  local ext_id="$1"
  append_gsettings_list org.gnome.shell enabled-extensions "$ext_id" || true
}

apt_update_once() {
  if [ "$APT_UPDATED" -eq 0 ]; then
    msg "Updating apt cache"
    apt update -y
    APT_UPDATED=1
  fi
}

apt_install() {
  local missing=() pkg
  for pkg in "$@"; do
    dpkg -s "$pkg" >/dev/null 2>&1 || missing+=("$pkg")
  done
  [ "${#missing[@]}" -eq 0 ] && return 0
  if ! is_root; then
    note_sudo_required "apt install ${missing[*]}"
    return 0
  fi
  apt_update_once
  DEBIAN_FRONTEND=noninteractive apt install -y "${missing[@]}"
}

reload_systemd_daemon() {
  run_as_target systemctl --user daemon-reload || true
}

enable_systemd_service() {
  local service_name="$1"
  run_as_target systemctl --user daemon-reload || true
  run_as_target systemctl --user enable "$service_name" || true
  run_as_target systemctl --user restart "$service_name" || true
}

# The monitor-window-hotkeys@local GNOME Shell extension (move-to-monitor,
# half-tiling, D-Bus tiling, and the Super+U send-mode itself) now lives in the
# standalone linux_monitor_window_hotkeys repository, which installs and enables
# it. This repository only *configures* the send-mode workspace key map on that
# already-installed extension (configure_workspace_send_extension_bindings),
# keeping the send-to-workspace hotkeys in sync with the user's workspace
# switch/move bindings without duplicating the extension.

configure_automatic_window_tiling() {
  msg "Configuring automatic window tiling"
  local installer="$AWT_DIR/install.sh"

  if [[ ! -f "$installer" ]]; then
    msg "Automatic window tiling repository not found at $AWT_DIR; skipping."
    return 0
  fi

  TARGET_USER="$TARGET_USER" bash "$installer" "$AWT_BINDING"
}

configure_albert_keybindings() {
  msg "Configuring Albert launcher keybindings"
  local path="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/albert-aring/"
  local binding
  binding="$(normalize_accelerator "$WS_ALBERT_TOGGLE_BINDING")"
  append_gsettings_list org.gnome.settings-daemon.plugins.media-keys custom-keybindings "$path"
  user_gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:"$path" name "'$WS_ALBERT_TOGGLE_NAME'"
  user_gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:"$path" command "'$WS_ALBERT_TOGGLE_COMMAND'"
  user_gsettings set org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:"$path" binding "'$binding'"
}

# Feature modules built on the helpers above.
# shellcheck source=workspace_popup_setup.sh
source "$WS_LIB_DIR/workspace_popup_setup.sh"
# shellcheck source=app_rules_setup.sh
source "$WS_LIB_DIR/app_rules_setup.sh"
# shellcheck source=auto_move_windows.sh
source "$WS_LIB_DIR/auto_move_windows.sh"
# shellcheck source=primary_paste.sh
source "$WS_LIB_DIR/primary_paste.sh"
