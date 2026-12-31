# Ace6-AERA

OnePlus Ace 6 (`PLQ110` / `ktm`) AERA Recovery source workspace.

This repository is a source/build monorepo, not a published recovery image.
It contains the AERA core snapshot, the Ace 6 device tree, the current FinaSU
coexistence patch/assets, the network pack, and the build scripts used for
the local experiments.

## Current source state
> **2026-12-31 更新（Test7-R5i-combined）**：合并 rec 分支 `rec-combined`：一个镜像同时带原厂 ODM HBP5 与 uwu Android 37 触摸栈，按内核自动选择（`osrelease` 含 `uwu` 用 uwu 栈）；旧触摸栈删除；网络动态读取；自动切卡 APN 保留，运营商中文映射和其他网络覆盖回退到底包 R5e；FinaSU 2.3.0。详见 `CHANGELOG.md`。


- AERA core: `1cabc50919d2587ba986f679f946f52963130fc1` (source snapshot).
- Device tree: current `device/oneplus/ktm` from `work2`.
- Root Manager now has a provider table with KernelSU, KernelSU Next, FinaSU,
  SukiSU Ultra, and BakaSU. `AERA_ENABLE_ROOT_MANAGER := 1` is set in the
  device tree.
- The FinaSU coexistence guard is included in the core source. When FinaSU
  is installed, other providers are locked but the FinaSU provider itself
  remains selectable and manageable.
- FinaSU provider assets are 2.3.0; old 2.2.x assets were removed from the active bundle.
- BakaSU's upstream release does not publish LKM assets. The pinned
  `v1.0.0` LKM is built by `build-bakasu-lkm.yml` and committed under
  `aera-core/prebuilt/aera/root/bakasu/`; its `ksud` is extracted from the
  official manager APK.
  BakaSU online LKM refresh falls back to the bundled provider because the
  upstream release has no LKM asset. Its official manager APK can still be
  downloaded online.
- The current Test 2 environment and FinaSU assets are under `assets/`.
- Build output images are **not** stored in git. The existing Test images are
  kept locally; GitHub blocks files over 100 MB.

Provider metadata is currently a compiled table in
`aeraui/features/root/root_manager.hpp`; adding another provider requires a
table entry, enum value, and bundled/online assets. Moving the table to an
external catalog is the next step for no-rebuild provider additions.

The Root Manager provider list is currently:

| ID | Provider | Manager package | ksud |
| --- | --- | --- | --- |
| `kernelsu` | KernelSU | `me.weishu.kernelsu` | `/sbin/ksud` |
| `kernelsu-next` | KernelSU Next | `com.rifsxd.ksunext` | `/sbin/ksud` |
| `finasu` | FinaSU | `me.yuki.fina` | `/sbin/ksud-fina` |
| `sukisu-ultra` | SukiSU Ultra | `com.sukisu.ultra` | `/sbin/ksud` |
| `bakasu` | BakaSU | `com.resukisu.resukisu`, `org.bakasu.bakasu` | `/sbin/ksud-baka` |

FinaSU's coexistence guard is still present: when a FinaSU installation is
detected, the other providers are locked from mutation, while FinaSU itself
remains selectable.

## Layout

```text
aera-core/                 AERA recovery source snapshot
device/oneplus/ktm/        Ace 6 device tree and target prebuilts
assets/finasu/             FinaSU app, LKM, ksud, ksuinit and license
assets/bakasu/             BakaSU app, LKM and ksud
assets/network-pack/       bundled network modules and firmware
patches/                   source patches applied by the build
tools/ktm/                 pinned-base image pipeline, manifest, provider/APN builds and tests
archive/tools/             historical Test 2/3 scripts and work directories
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

## Test 6 KTM image architecture (2026-12)

The KTM image is a **pinned base + source-controlled overlay**, not a full AOSP build:

- **Base (immutable, not rebuilt from this repo):** release `ktm-base-r5e` asset `R5e.img`
  SHA-256 `a3231f820a12b09236ebdb8edb64b04265eb4567f0c462c859f62f51821ceadd`.
- **Source overlay (built/copied by the repo):** `aera-cellular-provider` and
  `aera-mobile-apn` built by `tools/ktm/build-native.sh`; network scripts and
  Wi-Fi load-order files under `device/oneplus/ktm/recovery/root/`; every target
  is listed in `tools/ktm/image-manifest.json`.
- **One binary shim:** `system/bin/recovery` from the base is patched by
  `tools/ktm/sim_apn_shim.py` for the SIM-switch APN call. It is the only
  remaining binary patch; the UI executable is not rebuilt here.
- **Manifest:** `tools/ktm/image-manifest.json` is the single source for base SHA,
  overlay list, label, AVB settings and fingerprint. `build.py`, `audit.py` and
  the workflow read it; adding an overlay entry adds an auditable image file.
- **CI:** `.github/workflows/ktm-image.yml` runs on `main` (or manually):
  host tests, LVGL UI tests, then native builds, image build and audit. The
  flashable artifact is uploaded as `Ace6-KTM-<sha>` only when all tests pass.
- **Full source build:** `.github/workflows/build-recovery.yml` still requires a
  self-hosted runner with `/srv/aera/android16`; it is separate from this
  pinned-base workflow.

The former `r5f` branch was merged into `main`. Historical Test 2/3 scripts and
work directories were moved to `archive/tools/`.

- Architecture/maintenance log: [docs/Test6-维护记录.md](docs/Test6-维护记录.md)
- AERA upstream integration notes: [docs/AERA-upstream-接入说明.md](docs/AERA-upstream-接入说明.md)
- Version history: [CHANGELOG.md](CHANGELOG.md)
- Workflow: [.github/workflows/ktm-image.yml](.github/workflows/ktm-image.yml)
- Tool guide: [tools/ktm/README.md](tools/ktm/README.md)

Current official release: **v1.0.0 / Test 6 R5i** (cellular auto-retry, operator
MCC/MNC fallback, RAT 0x5c readback). Known issues reported on hardware:
(1) mobile data frequently drops back to 4G, and (2) the displayed operator
name may not match the actual SIM. These are recorded as known issues; no
further functional changes are planned. Known working baselines: R5b (auto APN
confirmed) and R5h (mostly working, cellular issues reported). Do not flash
R5c/R5d/R6. Recovery images are not stored in git; Actions artifacts expire
after 5 days.
