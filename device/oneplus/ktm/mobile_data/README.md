# OnePlus Ace 6 / PLQ110 mobile data

The provider, RMTFS and TFTP helpers are enabled for ktm with
`AERA_ENABLE_MOBILE_DATA=1`. The provider discovers the modem remoteproc and
QRTR service instances at runtime. AERA's auto-connect is opt-in and is not
started automatically by this build.

## Target NV selection

- The target project is `24851` (`/proc/oplusVersion/prjName`). The device has
  both `oplusstanvbk_a` and `oplusstanvbk_b` labels. The generic branch opens
  the active slot's original `oplusstanvbk_*` partition read-only.
- The donor-only project `23821` static image, its license and its build
  prebuilt are intentionally not included in this ktm tree. If the project is
  ever `23821`, the existing size/digest check fails closed; it must not fall
  back to a different project's image.
- The source still knows how to inspect the installed `oplusreserve1` feature
  record at `0x46a000`, or `0x493000` when `/dev/block/sda` exists. This was
  checked against the Ace 6 `/odm/bin/hw/mdm_feature` binary: its routine
  reads 0x3000 bytes, uses 0x46a000 plus 0x29000 for the UFS branch, and its
  strings refer to `oplusreserve1` and `/dev/block/sda`.

## Safety and status

RMTFS backs writable TFTP/RFS paths with RAM and opens the original NV
partition read-only. The provider copies the existing modem feature record
into shared RAM through `/dev/mdmfeature`; it does not generate an IMEI,
change an IMEI, or write NV partitions. Kernel data modules are loaded from the
installed ROM, not bundled into the recovery ramdisk.

The original Dodge source recorded live 4G tests. Those results do **not**
prove Ace 6 cellular connectivity. This ktm recovery build still needs a
decrypted `/data`, target modem firmware, an inserted SIM and live RF testing.
Keep the init-managed `aera-cellular` service rather than running an ADB
background daemon.


## Repack source overlay

For the pinned-base image builds, `aera_mobile_apn.c` is compiled by
`tools/ktm/build-native.sh`; its output is overlaid as `system/bin/aera-mobile-apn`.
The network shell scripts and the Wi-Fi load-order lists live under this
device tree's `recovery/root/` paths, so the same files are used by the
full-source build and by the pinned-base overlay. The provider is built from
`daemon.cpp` by the same script. See `image-manifest.json`.
