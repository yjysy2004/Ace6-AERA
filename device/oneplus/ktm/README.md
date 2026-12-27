# OnePlus Ace 6 (PLQ110 / ktm / project 24851) AERA device tree

This is a source adaptation for AERA Recovery. It is **not** a verified
recovery image and has not been compiled in the full Android tree.

## Source baseline

- AERA core: `1cabc50919d2587ba986f679f946f52963130fc1` from
  `AERA-Recovery/android_bootable_recovery`, branch `aera-16.0`.
- Device tree donor: `0569bd8344f77f043fa14ef60c14d9bede17e65a` from
  `AERA-Recovery/android_device_oneplus_dodge-AERA`.
- Apply the separate `aera-finasu-coexist.patch` to the AERA core tree.

## Target adaptations

- Screen reference `1080 x 2377` gives a `1440 x 3169` AERA UI for the
  1272 x 2800 panel. Adaptive rendering maps both display and touch.
- Original Ace 6 GPU, Adreno firmware, touch/HBP5/S3910 resources, touch
  daemons, fingerprint service, KeyMint/boot-control dependencies and
  target ODM libraries are kept in this device tree.
- Audio is kept enabled with the installed stock vendor AGM/PAL libraries.
  The recovery-side AGM service uses `--stock-agm`; no longer requires the
  donor `--dodge-stock-agm` marker. Audio has not been exercised on hardware.
- Mobile data is enabled with `AERA_ENABLE_MOBILE_DATA=1`. Project 24851 uses
  the active-slot `oplusstanvbk_a/b` partition read-only. The donor-only
  project 23821 static image is intentionally absent from this tree; its
  prebuilt dependency was removed. Do not restore that image to ktm.
- The donor NXP Weaver/StrongBox binaries and their init/manifest fragments
  are not included. Target fingerprint and credential components remain.
- The prepatch placeholders `99.87.36` and `2099-12-31` are replaced by the
  target release/date `17` and `2026-12-01` in the decrypt helper.
- FinaSU is preserved, not replaced. AERA's root manager detects it, lists
  modules read-only through the installed `/data/adb/ksud`, and refuses to
  patch, roll back, install, or modify its Root setup. AERA's own
  KernelSU/Next/SukiSU installers must not be used against FinaSU.

## Build on a Linux AOSP tree

Preserve executable modes when copying this tree. The Android shared-storage
FUSE view used on the phone cannot store executable bits, so copy from the
source archive on Linux, not with a mode-stripping file transfer.

1. Sync the AERA manifest and the pinned core. Follow:
   `repo init -u https://github.com/AERA-Recovery/android_manifest.git -b aera-16.0`
   and `repo sync -c --force-sync --no-clone-bundle --no-tags -j$(nproc)`.
2. Place this tree at `device/oneplus/ktm` and apply
   `aera-finasu-coexist.patch` in the AERA core tree.
3. Choose the ktm lunch target shown by `lunch` (the upstream device tree
   declares `twrp_ktm-eng`; the AERA manifest README uses the
   `twrp_*-bp2a-eng` form for its current builds). Do not reuse a Dodge
   target name for an Ace 6 build.
4. Run `source build/envsetup.sh`, the selected `lunch` target, then
   `mka adbd recoveryimage`.
5. Before any flash, inspect the final ramdisk contents, hardware hashes,
   AVB/footer, and the current slot's rollback path. This source tree does
   not prove bootability, decryption, cellular registration, or audio.
