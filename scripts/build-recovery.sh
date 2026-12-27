#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
TREE="${AOSP_TREE:-/srv/aera/android16}"
JOBS="${JOBS:-$(nproc)}"

cd "$TREE"
source build/envsetup.sh
lunch twrp_ktm-eng

export USE_CCACHE=1
export CCACHE_DIR="${CCACHE_DIR:-/srv/aera/ccache}"
export CCACHE_MAXSIZE="${CCACHE_MAXSIZE:-8G}"
mkdir -p "$CCACHE_DIR"

mka -j"$JOBS" adbd recoveryimage

echo "Recovery image: $TREE/out/target/product/ktm/recovery.img"
