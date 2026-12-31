#!/system/bin/sh
# Single recovery image: stock ODM HBP5 stack by default; UwU Android 37 stack on UwU kernel.
PATH=/system/bin:/sbin:/vendor/bin
src=/vendor/aera-touch-uwu
rel=$(cat /proc/sys/kernel/osrelease 2>/dev/null)
case "$rel" in
  *uwu*)
    mkdir -p /odm/bin/hw /odm/lib64 /vendor/lib64 /vendor/firmware/tp/ktm
    cp -f "$src/bin/hw/vendor-oplus-hardware-touch-V2-hbp5-service" /odm/bin/hw/vendor-oplus-hardware-touch-V2-hbp5-service
    chmod 0755 /odm/bin/hw/vendor-oplus-hardware-touch-V2-hbp5-service
    for f in vendor.oplus.hardware.touch-V2-ndk.so libolc_vnd.so libtinyxml2-v34.so; do
      cp -f "$src/lib64/$f" "/odm/lib64/$f"
      cp -f "$src/lib64/$f" "/vendor/lib64/$f"
    done
    cp -f "$src/firmware/vnd_custom_config_main.xml" /vendor/firmware/tp/ktm/vnd_custom_config_main.xml
    echo "AERA touch: uwu stack ($rel)" >> /tmp/recovery.log
    ;;
  *)
    echo "AERA touch: stock stack ($rel)" >> /tmp/recovery.log
    ;;
esac
