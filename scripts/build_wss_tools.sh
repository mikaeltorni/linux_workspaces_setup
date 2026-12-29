#!/usr/bin/env bash
# build_wss_tools.sh — Build the wss-tools Rust binary for installers and CI.
#
# Preference order:
#   1. Local cargo/rustc (PATH or ~/.cargo/bin) — always run incremental
#      `cargo build --release --locked` then install into dist/wss-tools.
#   2. Existing fresh dist/wss-tools only when cargo is unavailable and sources
#      are not newer than the binary (offline / no-toolchain fallback).
#   3. Docker/Podman rust:1.99.1-bookworm image when cargo is missing.
#   4. Fresh executable in target/release only when no engine is available.
#
# Usage:
#   bash scripts/build_wss_tools.sh           # build into dist/wss-tools
#   bash scripts/build_wss_tools.sh --print   # print path to binary (build if needed)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DIST_DIR="$REPO_ROOT/dist"
BIN_NAME=wss-tools
PRINT_ONLY=0
RUST_IMAGE="${WS_RUST_IMAGE:-rust:1.99.1-bookworm}"

log() { printf '[build_wss_tools] %s\n' "$*" >&2; }

# shellcheck source=../.installer-support/rust_build_helpers.sh
source "$REPO_ROOT/.installer-support/rust_build_helpers.sh"

# Print accepted builder flags to stderr.
# Parameters: none. Returns: zero.
usage() {
  cat >&2 <<'EOF'
Usage: bash scripts/build_wss_tools.sh [--bin wss-tools|app-rules-rules] [--print]

Build the requested native release binary into dist/.
With --print, also write the absolute binary path to stdout.
EOF
}

# Parse the requested native target without invoking a build.
# Parameters: $@ - raw builder flags.
# Returns: zero with BIN_NAME/PRINT_ONLY set, or usage failure.
parse_build_args() {
  while [ $# -gt 0 ]; do
    case "$1" in
      --bin)
        [ $# -ge 2 ] || { usage; return 1; }
        case "$2" in wss-tools|app-rules-rules) BIN_NAME="$2" ;; *) usage; return 1 ;; esac
        shift 2 ;;
      --print) PRINT_ONLY=1; shift ;;
      -h|--help) usage; exit 0 ;;
      *) log "Unknown argument: $1"; usage; return 1 ;;
    esac
  done
}

# Publish a complete executable with a single rename in the destination directory.
# Parameters: $1 - release executable to copy.
# Returns: zero after publication, failure with the previous binary intact otherwise.
publish_binary() (
  printf 'source=%s\n' "$1" >&2
  local staged
  mkdir -p "$DIST_DIR" || exit 1
  staged="$(mktemp "$DIST_BIN.XXXXXXXX")" || exit 1
  trap 'rm -f -- "$staged"' EXIT
  install -m 0755 "$1" "$staged" || exit 1
  mv -fT -- "$staged" "$DIST_BIN" || exit 1
  printf 'status=0\n' >&2
)

# Build and stage the requested binary with the invoking developer toolchain.
# Parameters: none. Returns: build/install status.
build_with_cargo() {
  printf "parameters=none\n" >&2
  log "Building with local cargo…"
  (
    cd "$REPO_ROOT"
    cargo build --locked --release --bin "$BIN_NAME" || exit 1
    publish_binary "${CARGO_TARGET_DIR:-target}/release/$BIN_NAME"
  )
  local status=$?
  printf "status=%s\n" "$status" >&2
  return "$status"
}

# Build the requested binary in the established rootless container fallback.
# Parameters: $1 - detected container engine.
# Returns: build or publication status.
build_with_container() {
  printf 'engine=%s\n' "$1" >&2
  local engine="$1"
  log "Building with $engine ($RUST_IMAGE)…"
  mkdir -p "$DIST_DIR" "$REPO_ROOT/target"
  "$engine" run --rm \
    --user "$(id -u):$(id -g)" \
    -e CARGO_HOME=/src/.cargo-container \
    -e CARGO_TARGET_DIR=/src/target \
    -v "$REPO_ROOT:/src:rw" \
    -w /src \
    "$RUST_IMAGE" \
    cargo build --locked --release --bin "$BIN_NAME" || exit 1
  publish_binary "$TARGET_BIN"
  local status=$?
  printf "status=%s\n" "$status" >&2
  return "$status"
}

# Dispatch the existing local/container/fresh-binary build policy.
# Parameters: $@ - raw builder flags. Returns: ready binary path or exits on failure.
main() {
  printf "argv=<%s flags>\n" "$#" >&2
  parse_build_args "$@" || { printf "status=1\n" >&2; return 1; }
  local engine
  DIST_BIN="$DIST_DIR/$BIN_NAME"
  TARGET_BIN="$REPO_ROOT/target/release/$BIN_NAME"
  if ensure_cargo_on_path; then
    build_with_cargo
  elif dist_is_fresh; then
    log "Using existing $DIST_BIN (cargo unavailable; sources not newer)"
  elif engine="$(container_engine)"; then
    build_with_container "$engine"
  elif DIST_BIN="$TARGET_BIN" dist_is_fresh; then
    log "WARNING: promoting existing $TARGET_BIN without rebuild (no cargo/container)"
    publish_binary "$TARGET_BIN"
  else
    log "Cannot build $BIN_NAME: install cargo (rustup or apt install cargo) or docker/podman."
    exit 1
  fi

  if ! have_binary "$DIST_BIN"; then
    log "Build finished but $DIST_BIN is missing or not executable."
    exit 1
  fi

  reclaim_build_artifacts_for_invoker || exit 1

  if [ "$PRINT_ONLY" -eq 1 ]; then
    printf '%s\n' "$DIST_BIN"
  else
    log "Ready: $DIST_BIN"
  fi
  local status=$?
  printf "status=%s\n" "$status" >&2
  return "$status"
}

main "$@"
