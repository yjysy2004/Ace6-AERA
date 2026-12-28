# Ace 6 PLQ110 / ktm R5h

This job repacks the pinned R5e image and adds the R2 beta3 kernel Wi-Fi module load-order under vendor/aera-network/modules/6.6.118-android15-8-ace6-r2-daily-root-4k (same ge106 module set). It rebuilds the cellular provider with the Android NDK. UI and translations are tested from source but are NOT rebuilt into the precompiled recovery executable. The separate full source workflow requires a self-hosted builder.

Before the first push, attach the verified Test6-R5e recovery image as R5e.img to the private repository's ktm-base-r5e release. Never commit the image. The workflow checks SHA-256 after cache restore, runs ARM64 tests with mocked property and SIM calls, rebuilds the full 100 MiB image and verifies the ramdisk and unsigned AVB hash footer. Artifacts expire in five days. No automatic flashing.

Local: use Python 3.12 with liblz4.so.1 and requirements.txt. Run `bash tools/r5f/provider.sh` with NDK_ROOT set, then `python -B tools/r5f/test_switch.py` then `python -B tools/r5f/build.py /path/to/R5e.img new-output-dir`.

Hardware untested. Only the SIM selection UI call is redirected. APNs matching the current automatic value are treated as automatic, even when typed manually. Missing or long values fall back to original handling. SIM request acceptance is not proof of data connectivity. RAT override is off by default. Padded UTF-8 is handled in the provider. The R2 beta3 kernel package is separate and is not included in recovery.img.
