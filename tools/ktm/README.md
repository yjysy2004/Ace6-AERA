# Ace 6 PLQ110 / ktm pinned-base image pipeline

This directory builds a 100 MiB recovery image from a **pinned base** plus a
**source-controlled overlay**. It does not compile AOSP or the AERA UI
executable; the full-source workflow is `.github/workflows/build-recovery.yml`.

## Files

- `image-manifest.json` — single source of truth: base release/asset/SHA, overlay
  list, label, AVB settings, fingerprint, recovery shim inputs.
- `build-native.sh` — builds `build/native/aera-cellular-provider` and
  `build/native/aera-mobile-apn` from the ktm device tree.
- `build.py` — reads the manifest, applies the overlay and the one recovery
  shim, writes `recovery.img`, `port.json`, `SHA256SUMS`, AVB reports.
- `sim_apn_shim.py` — the only binary patch: SIM-switch APN call in
  `system/bin/recovery`; the UI executable itself is not rebuilt.
- `image.py`, `avbtool.py` — CPIO/LZ4 and AVB helpers.
- `test_sim_apn_shim.py` — 240 randomized-base ARM64 shim tests.
- `checks/` — host tests, LVGL simulation tests, image audit, provider check,
  APN helper cases. `host.py` and `ui.py` use the `aera-core` snapshot; `audit.py`
  verifies each overlay file against its source/built output.
- `ndk/` — pinned jsoncpp, tinyxml2 and cutils shim sources used by the
  provider build.

## Local build

Run from the repository root:

```bash
export NDK_ROOT=/opt/android-ndk-r30
# Optional on hosts without NDK clang binaries:
# export RESOURCE_DIR="$NDK_ROOT/toolchains/llvm/prebuilt/linux-x86_64/lib/clang/21"
# CC=clang CXX=clang++
bash tools/ktm/build-native.sh
python3 -B tools/ktm/test_sim_apn_shim.py
python3 -B tools/ktm/build.py /path/to/R5e.img build/image
python3 -B tools/ktm/checks/audit.py build/image/recovery.img --mock
```

The base asset is also published as `R5e.img` in release `ktm-base-r5e`.
Hardware is not tested by any local command. The manifest's base SHA is checked
before building; an output directory must not already exist.

## CI

`.github/workflows/ktm-image.yml` runs host tests and LVGL UI tests, then builds
the native components, builds the image and audits it. It uploads the flashable
artifact as `Ace6-KTM-<sha>` only when both test jobs pass. Reports are always
uploaded for five days.

## Scope boundaries

Source-controlled now: cellular provider, APN helper, network shell scripts,
Wi-Fi load-order files, label/AVB metadata and tests. Still prebuilt: the R5e
base, including the AERA UI executable, plus the single recovery shim.

Maintenance log: [docs/Test6-维护记录.md](../../docs/Test6-维护记录.md).
Version history: [CHANGELOG.md](../../CHANGELOG.md).
