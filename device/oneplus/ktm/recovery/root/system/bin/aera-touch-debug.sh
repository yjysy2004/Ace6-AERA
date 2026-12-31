#!/system/bin/sh
PATH=/system/bin:/sbin:/vendor/bin:/vendor/xbin
export PATH

mount_metadata() {
    if ! grep -q ' /metadata ' /proc/mounts 2>/dev/null; then
        mkdir -p /metadata 2>/dev/null
        mount -t f2fs -o rw /dev/block/bootdevice/by-name/metadata /metadata 2>/dev/null
    fi
}

dump() {
    OUT="$1"
    {
        echo "=== date ==="
        date
        echo "=== props ==="
        getprop | grep -E 'twrp.modules.loaded|ro.boot|ro.build.version|ro.product|init.svc.(vendor.touch|touchDaemon)|post.decrypt|vendor.touch'
        echo "=== hbp/touch devices ==="
        ls -l /dev/hbp* /dev/tp_misc* /dev/tcm_hbp* 2>&1
        echo "=== modules ==="
        cat /proc/modules 2>&1 | grep -E 'hbp|s3910|synaptics|tp_'
        echo "=== services ==="
        getprop init.svc.vendor.touch-aidl-2
        getprop init.svc.touchDaemon
        echo "=== dmesg tail ==="
        dmesg 2>&1 | tail -500
        echo "=== recovery.log tail ==="
        tail -600 /tmp/recovery.log 2>&1
        echo "=== /proc/touchpanel ==="
        ls -l /proc/touchpanel 2>&1
        echo "=== input devices ==="
        cat /proc/bus/input/devices 2>&1
    } > "$OUT" 2>&1
    chmod 0644 "$OUT" 2>/dev/null
    sync
}

sleep 20
mount_metadata
dump /metadata/aera-touch-debug.txt
# If /metadata is not writable, keep a copy in /tmp as a fallback.
if [ ! -s /metadata/aera-touch-debug.txt ]; then
    dump /tmp/aera-touch-debug.txt
fi
sleep 30
mount_metadata
dump /metadata/aera-touch-debug-2.txt
