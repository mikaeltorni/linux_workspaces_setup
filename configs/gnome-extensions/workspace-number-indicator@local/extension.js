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
