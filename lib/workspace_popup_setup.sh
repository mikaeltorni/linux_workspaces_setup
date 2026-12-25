#!/usr/bin/env bash
# workspace_popup_setup.sh - numbered workspace popup extension installation.
#
# Sourced by workspace_setup.sh, which defines the environment and shared helpers.

# configure_workspace_number_popup_extension - install and enable the numbered
# workspace popup GNOME Shell extension from this repository's configs.
#   Parameters: none; reads TARGET_HOME and WS_CONFIG_DIR.
#   Returns: zero after the files are written and the extension is enabled.
configure_workspace_number_popup_extension() {
  msg "Installing local GNOME Shell numbered workspace popup"
  local ext_id="workspace-number-indicator@local"
  local ext_src="$WS_CONFIG_DIR/gnome-extensions/$ext_id"
  local ext_dir="$TARGET_HOME/.local/share/gnome-shell/extensions/$ext_id"
  run_as_target mkdir -p "$ext_dir"
  run_as_target cp "$ext_src/metadata.json" "$ext_src/extension.js" "$ext_src/stylesheet.css" "$ext_dir/"
  enable_shell_extension "$ext_id"
}
