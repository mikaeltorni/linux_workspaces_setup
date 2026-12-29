#!/usr/bin/env bash
# Exercise the builder without access to a host toolchain or container daemon.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
fixture="$(mktemp -d)"
trap 'rm -rf -- "$fixture"' EXIT
repo="$fixture/repo"
mkdir -p "$fixture/bin" "$repo"/{scripts,.installer-support,src,dist,target/release}
cp "$root/scripts/build_wss_tools.sh" "$repo/scripts/"
cp "$root/.installer-support/rust_build_helpers.sh" "$repo/.installer-support/"
touch "$repo/Cargo.toml" "$repo/Cargo.lock" "$repo/src/main.rs"
for tool in bash dirname find head grep id mkdir install mktemp mv rm; do
  ln -s "$(command -v "$tool")" "$fixture/bin/$tool"
done
cat > "$fixture/engine" <<'ENGINE'
#!/bin/bash
[[ "$scenario" != failed* ]] || exit 17
printf 'built\n' > "$target"
ENGINE
chmod +x "$fixture/engine"
target="$repo/target/release/wss-tools"
dist="$repo/dist/wss-tools"
for scenario in failed-stale failed-fresh install-error success offline-stale offline-fresh; do
  echo "Testing $scenario"
  ln -sf "$fixture/engine" "$fixture/bin/docker"
  ln -sf "$(command -v install)" "$fixture/bin/install"
  printf 'old\n' > "$dist"
  printf 'cached\n' > "$target"
  chmod +x "$dist" "$target"
  touch -d '2001-01-01' "$dist"
  if [[ "$scenario" == *-stale ]]; then touch -d '2001-01-01' "$target"; fi
  if [[ "$scenario" == offline-* ]]; then rm "$fixture/bin/docker"; fi
  if [[ "$scenario" == install-error ]]; then
    rm "$fixture/bin/install"
    printf '%s\n' '#!/bin/bash' 'echo partial > "${!#}"' 'exit 9' > "$fixture/bin/install"
    chmod +x "$fixture/bin/install"
  fi
  status=0
  result="$(env -i HOME="$fixture" PATH="$fixture/bin" scenario="$scenario" target="$target" \
    bash "$repo/scripts/build_wss_tools.sh" --print)" || status=$?
  case "$scenario" in
    success|offline-fresh)
      [[ "$status" == 0 && "$result" == "$dist" && -x "$dist" ]]
      expected=built
      if [[ "$scenario" == offline-fresh ]]; then expected=cached; fi ;;
    *)
      [[ "$status" != 0 && -z "$result" ]]
      expected=old ;;
  esac
  [[ "$(<"$dist")" == "$expected" ]]
  [[ "$(find "$repo/dist" -type f)" == "$dist" ]]
done
