#!/usr/bin/env bash
# workspace_popup_setup.sh - numbered workspace popup extension payload and installation.
#
# Sourced by workspace_setup.sh, which defines the environment and shared helpers.

# write_workspace_popup_metadata EXT_DIR - write the popup extension's metadata.json payload into EXT_DIR.
#   Parameters: $1 - absolute extension directory under the target user's home.
#   Returns: tee's exit status for the heredoc write.
write_workspace_popup_metadata() {
  run_as_target tee "$1/metadata.json" >/dev/null <<'EOF'
{
  "uuid": "workspace-number-indicator@local",
  "name": "Numbered Workspace Popup",
  "description": "Show workspace numbers in the workspace switcher popup",
  "shell-version": ["45", "46", "47", "48", "49", "50"],
  "version": 5
}
EOF
}

# write_workspace_popup_extension_js EXT_DIR - write the popup extension's extension.js payload into EXT_DIR.
#   Parameters: $1 - absolute extension directory under the target user's home.
#   Returns: tee's exit status for the heredoc write.
write_workspace_popup_extension_js() {
  run_as_target tee "$1/extension.js" >/dev/null <<'EOF'
import Clutter from 'gi://Clutter';
import St from 'gi://St';
import { Extension } from 'resource:///org/gnome/shell/extensions/extension.js';
import * as WorkspaceSwitcherPopup from 'resource:///org/gnome/shell/ui/workspaceSwitcherPopup.js';

export default class NumberedWorkspacePopupExtension extends Extension {
  enable() {
    const popupProto = WorkspaceSwitcherPopup.MonitorWorkspaceSwitcherPopup?.prototype
      ?? WorkspaceSwitcherPopup.WorkspaceSwitcherPopup?.prototype;
    const redisplayMethodName = popupProto?.redisplay ? 'redisplay' : popupProto?._redisplay ? '_redisplay' : null;
    if (!popupProto || !redisplayMethodName) {
      console.warn('Numbered Workspace Popup: unsupported GNOME Shell workspace switcher API');
      return;
    }
    this._popupProto = popupProto;
    this._redisplayMethodName = redisplayMethodName;
    this._originalRedisplay = popupProto[redisplayMethodName];
    popupProto[redisplayMethodName] = function(activeWorkspaceIndex = null) {
      const activeIndex = Number.isInteger(activeWorkspaceIndex) ? activeWorkspaceIndex : this._activeWorkspaceIndex;
      this._list.destroy_all_children();
      for (let i = 0; i < global.workspace_manager.n_workspaces; i++) {
        const label = new St.Label({ style_class: 'workspace-number-popup-label', text: `${i + 1}` });
        const indicator = new St.Bin({
          style_class: 'ws-switcher-indicator workspace-number-popup-indicator',
          child: label,
          x_align: Clutter.ActorAlign.CENTER,
          y_align: Clutter.ActorAlign.CENTER,
        });
        if (i === activeIndex)
          indicator.add_style_pseudo_class('active');
        this._list.add_child(indicator);
      }
    };
  }

  disable() {
    if (this._originalRedisplay && this._popupProto && this._redisplayMethodName)
      this._popupProto[this._redisplayMethodName] = this._originalRedisplay;
    this._originalRedisplay = null;
    this._redisplayMethodName = null;
    this._popupProto = null;
  }
}
EOF
}

# write_workspace_popup_stylesheet EXT_DIR - write the popup extension's stylesheet.css payload into EXT_DIR.
#   Parameters: $1 - absolute extension directory under the target user's home.
#   Returns: tee's exit status for the heredoc write.
write_workspace_popup_stylesheet() {
  run_as_target tee "$1/stylesheet.css" >/dev/null <<'EOF'
.workspace-number-popup-indicator {
  min-width: 44px;
  min-height: 32px;
  margin: 2px 0;
  padding: 0;
  border-radius: 5px;
  border: 1px solid rgba(238, 238, 236, 0.22);
  background-color: rgba(238, 238, 236, 0.16);
}
.workspace-number-popup-indicator:active {
  border-color: rgba(238, 238, 236, 0.95);
  background-color: #eeeeec;
}
.workspace-number-popup-label {
  font-size: 14px;
  font-weight: 700;
  color: rgba(255, 255, 255, 0.82);
}
.workspace-number-popup-indicator:active .workspace-number-popup-label {
  color: #2e3436;
}
EOF
}

# configure_workspace_number_popup_extension - install and enable the local numbered
# workspace popup GNOME Shell extension by writing its three payload files and
# enabling the extension id.
#   Parameters: none; reads TARGET_HOME.
#   Returns: zero after the files are written and the extension is enabled.
configure_workspace_number_popup_extension() {
  msg "Installing local GNOME Shell numbered workspace popup"
  local ext_id="workspace-number-indicator@local"
  local ext_dir="$TARGET_HOME/.local/share/gnome-shell/extensions/$ext_id"

  run_as_target mkdir -p "$ext_dir"
  write_workspace_popup_metadata "$ext_dir"
  write_workspace_popup_extension_js "$ext_dir"
  write_workspace_popup_stylesheet "$ext_dir"
  enable_shell_extension "$ext_id"
}
