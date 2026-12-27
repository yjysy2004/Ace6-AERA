#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
TREE="${AOSP_TREE:-/srv/aera/android16}"
JOBS="${JOBS:-$(nproc)}"
PATCH="$ROOT/patches/aera-finasu-coexist.patch"

command -v repo >/dev/null 2>&1 || {
  echo "repo is required on the self-hosted runner" >&2
  exit 1
}

mkdir -p "$TREE"
cd "$TREE"

if [ ! -d .repo ]; then
  repo init -u https://github.com/AERA-Recovery/android_manifest.git -b aera-16.0
fi
repo sync -c --force-sync --no-clone-bundle --no-tags -j"$JOBS"

rsync -a --delete --exclude=.git "$ROOT/aera-core/" bootable/recovery/
rsync -a --delete "$ROOT/device/oneplus/ktm/" device/oneplus/ktm/

if [ -f "$PATCH" ] && ! grep -q FinaSUMarkers \
    bootable/recovery/aeraui/features/root/finasu_guard.hpp 2>/dev/null; then
  (cd bootable/recovery && patch -p1 --forward < "$PATCH")
fi

echo "AOSP tree ready at $TREE"
