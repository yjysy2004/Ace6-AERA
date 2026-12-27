AERA Ace 6 versioned network module/firmware fallback pack.

modules/<kernel-release>/:
  OnePlus: 6.6.118-android15-8-ge10635625ae9-abogki577807702-4k
    Source: OTA vendor_dlkm matching the current OnePlus phone build.
    Includes the network dependency closure (45 entries; rfkill is external).
  UwU: 6.6.142-android15-8-4k-uwu
    Source: UwU vendor_dlkm.
    Includes the network dependency closure (81 entries; rfkill is external).
    UwU native boot and UwU AK3 share this release/module pack.
  OnePlus AK3 is not included yet; its module directory is reserved.

  Each directory contains dependency closure modules plus:
    load-order.txt  - dependency-first lines "file.ko|module_name"
    manifest.json   - source/release/root metadata

  The running recovery selects the directory by
  /proc/sys/kernel/osrelease. It never mixes OnePlus and UwU modules.

firmware/odm/kiwi/: target /odm/etc/wifi/kiwi files.
firmware/modem/kiwi/: target /vendor/firmware_mnt/image/kiwi files.
The two firmware trees are kept separate because bdwlan.elf and regdb.bin
have different contents in ODM and modem. The recovery prefers installed
firmware; these are fallback copies.

rfkill.ko is not in either vendor_dlkm image; it comes from system_dlkm.
The load order lists it and the loader will try the installed system_dlkm
or vendor_dlkm path when the pack does not contain it.
