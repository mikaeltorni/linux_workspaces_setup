#!/usr/bin/env bash
# primary_paste.sh - X11 primary-selection paste blocker build and user service.
#
# Sourced by workspace_setup.sh, which defines the environment and shared helpers.

# Build the pinned public XMousePasteBlock source as the target user.
# Parameters: $1 - absolute destination for the executable.
# Returns: zero when installed, or nonzero if the checkout or build fails.
build_primary_paste_block() (
  printf 'destination=%s\n' "$1" >&2
  local destination="$1" checkout status=0
  local upstream="https://github.com/milaq/XMousePasteBlock.git"
  local revision="c4ee870d30af5c5a37f8d4a2eb05197ae7ec4a1e"

  if ! run_as_target mkdir -p "$(dirname "$destination")" ||
     ! checkout="$(run_as_target mktemp -d "$(dirname "$destination")/.xmousepasteblock-build.XXXXXXXX")"; then
    printf '1\n' >&2
    return 1
  fi
  trap 'run_as_target rm -rf -- "$checkout"' EXIT
  run_as_target git -C "$checkout" init -q &&
    run_as_target env GIT_TERMINAL_PROMPT=0 git -C "$checkout" fetch -q --depth=1 "$upstream" "$revision" &&
    run_as_target git -C "$checkout" checkout -q --detach "$revision" &&
    run_as_target make -C "$checkout" &&
    run_as_target chmod 0755 "$checkout/xmousepasteblock" &&
    run_as_target mv -T -- "$checkout/xmousepasteblock" "$destination" || status=$?
  printf '%s\n' "$status" >&2
  return "$status"
)

# Install and enable the X11 primary-selection paste blocker.
# Parameters: none.
# Returns: zero after configuration or root-package deferral, otherwise nonzero.
configure_primary_paste_block() {
  printf 'parameters=none\n' >&2
  msg "Configuring primary clipboard lock (xmousepasteblock)"
  local bin_path="$TARGET_HOME/.local/bin/xmousepasteblock"
  local service_file="$TARGET_HOME/.config/systemd/user/xmousepasteblock.service"
  local service="${service_file##*/}" package status
  local -a packages=(git make gcc pkg-config libev-dev libx11-dev libxi-dev)

  if [[ ! -f "$bin_path" || ! -x "$bin_path" ]]; then
    if ! apt_install "${packages[@]}"; then
      printf '1\n' >&2
      return 1
    fi
    for package in "${packages[@]}"; do
      if ! dpkg -s "$package" >/dev/null 2>&1; then
        msg "Primary paste blocker deferred until its build packages are installed."
        printf '0\n' >&2
        return 0
      fi
    done
    if ! build_primary_paste_block "$bin_path"; then
      msg "Could not build the pinned xmousepasteblock source."
      printf '1\n' >&2
      return 1
    fi
  fi

  if ! run_as_target mkdir -p "$(dirname "$service_file")" ||
     ! run_as_target tee "$service_file" >/dev/null <<EOF
[Unit]
Description=xmousepasteblock - lock primary clipboard selection
After=graphical-session.target

[Service]
Type=simple
ExecStart=$bin_path
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
EOF
  then
    printf '1\n' >&2
    return 1
  fi

  if ! run_as_target systemctl --user enable --no-reload "$service"; then
    printf '1\n' >&2
    return 1
  fi
  status=0
  if [[ -S "$RUNTIME_DIR/bus" ]]; then
    run_as_target systemctl --user daemon-reload &&
      run_as_target systemctl --user restart "$service" || status=$?
  fi
  printf '%s\n' "$status" >&2
  return "$status"
}
