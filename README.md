# Ace6-AERA

OnePlus Ace 6 (`PLQ110` / `ktm`) AERA Recovery source workspace.

This repository is a source/build monorepo, not a published recovery image.
It contains the AERA core snapshot, the Ace 6 device tree, the current FinaSU
coexistence patch/assets, the network pack, and the build scripts used for
the local experiments.

## Current source state

- AERA core: `1cabc50919d2587ba986f679f946f52963130fc1` (source snapshot).
- Device tree: current `device/oneplus/ktm` from `work2`.
- The FinaSU coexistence guard is in `patches/aera-finasu-coexist.patch` and
  is applied by the build script.
- The current Test 2 environment and FinaSU assets are under `assets/`.
- Build output images are **not** stored in git. The existing Test images are
  kept locally; GitHub blocks files over 100 MB.

The root-manager source still has the upstream three-provider enum
(KernelSU, KernelSU Next, SukiSU Ultra). The FinaSU provider registration,
BakaSU support, and the external provider registry are the next source
changes; do not treat the current tree as the final provider list.

## Layout

```text
aera-core/                 AERA recovery source snapshot
device/oneplus/ktm/        Ace 6 device tree and target prebuilts
assets/finasu/             FinaSU app, LKM, ksud, ksuinit and license
assets/network-pack/       bundled network modules and firmware
patches/                   source patches applied by the build
tools/                     build/verification scripts and source references
docs/                      current notes and test descriptions
reference/dodge-device-tree/  donor device tree for provenance
scripts/                   AOSP sync, overlay and build helpers
```

## Build requirements

The AERA manifest is Android 16 / AOSP. A GitHub-hosted runner does not have
enough disk for the full AOSP 16 tree, and the 10 GB Actions cache is not a
substitute. Use a persistent self-hosted Linux runner with:

- x86_64 Linux and at least 150 GB free on a Linux filesystem;
- `repo`, Git, Java, the AOSP build dependencies, and `rsync`;
- a persistent workspace at `/srv/aera/android16`;
- a persistent ccache at `/srv/aera/ccache`.

The workflow uses the `self-hosted`, `linux`, `x64`, `aera` labels. A runner
with those labels must be registered before dispatching the workflow.

## Build

```bash
export AOSP_TREE=/srv/aera/android16
export JOBS=$(nproc)
scripts/sync-aosp.sh
scripts/build-recovery.sh
```

The target is `twrp_ktm-eng`; the output is
`out/target/product/ktm/recovery.img`.

`scripts/sync-aosp.sh` keeps the official AERA manifest checkout, overlays
`aera-core` and `device/oneplus/ktm`, then applies the source patches. The
AOSP `bootable/recovery/.git` is preserved.

## Cache and failure recovery

The self-hosted AOSP tree and `out/` are persistent, so a failed build can be
resumed. The workflow also restores and saves ccache with
`actions/cache/restore` / `actions/cache/save`; the save step runs with
`if: always()`, including after a failed compile. The cache key includes the
source hash and a run-specific suffix; later runs restore the newest prefix.
