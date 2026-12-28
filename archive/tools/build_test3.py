#!/usr/bin/env python3
"""Build the unofficial PLQ110 AERA Test 3 recovery from Test 2."""
from pathlib import Path
import sys, os, re, json, stat, shutil, struct, hashlib, zlib, subprocess as sp
import importlib.util

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE / '阶段04'))
sys.path.insert(0, str(BASE))
from build_test1 import parse, pack, sec, texts, roundtrip
from inspect_ktm import require, sha, ramdisk, files

TEST2 = HERE / 'Test2/recovery.img'
TEST2_INFO = json.loads((HERE / 'Test2/port.json').read_bytes())
TEST2_SHA = TEST2_INFO['image_sha256']
STOCK = Path('/storage/emulated/0/镜像/recovery.img')
STOCK_SHA = '43933d96cda42b247b3457b16c30b5af34996c13d7a8c2f04d2ab8c3dcfe660d'
NIGHTLY_SHA = '9065608d31fc1ab08ef3e9a1060762c1fe08b3c3db577f9e00119f486fb970df'
MAIN = 'system/bin/recovery'
WIFI_RC = 'init.recovery.wifi.rc'
WIFI_SCRIPT = 'system/bin/aera-wifi-prepare'
PROP = 'prop.default'
PORT_NOTE = 'system/etc/ktm-port.txt'
CATALOG_OFF = 0x284080
CATALOG_OLD_SIZE = 993895
CATALOG_OLD_EXPANDED = 3440856
CATALOG_NEW_ZSTD = 'zstd'
ZH_CN_LITERAL = 0x72241
EN_LITERAL = 0x838d8
EARLY_LANG_ADDS = [
    0x5d634c, 0x5d63b4, 0x5d641c,
    0x892788, 0x8927f8,
    0x8a3018, 0x8a3048, 0x8a306c,
    0x8bbea8, 0x8bbee8, 0x8bbf0c,
]
AOSP = BASE / '阶段04/aosp'
TOOLS = {
    'mkbootimg.py': '37d84b3d162e0bc62e36c1f4e1c63c85ea0caa9f29be023eb2f8efe006ad948c',
    'unpack_bootimg.py': 'a9d260978a63bd06a24b6347e7dee8a28ff96639793caea15dff6aa491316308',
    'avbtool.py': 'e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b',
}
NETWORK_PACK = HERE / 'network-pack'
NETWORK_MODULES = NETWORK_PACK / 'modules'
NETWORK_FIRMWARE_ODM = NETWORK_PACK / 'firmware/odm'
NETWORK_FIRMWARE_MODEM = NETWORK_PACK / 'firmware/modem'
NETWORK_IMAGE_DIR = 'vendor/aera-network'
ONEPLUS_RELEASE = '6.6.118-android15-8-ge10635625ae9-abogki577807702-4k'
UWU_RELEASE = '6.6.142-android15-8-4k-uwu'
NO_I18N = os.environ.get('AERA_NO_I18N') == '1'
VARIANT = 'Test3-noi18n' if NO_I18N else 'Test3'
PROVIDER_LAUNCH = 'system/bin/aera-cellular-launch'
INITRC = 'system/etc/init/hw/init.rc'
UEVENTD = 'vendor/etc/ueventd.rc'

WIFI_RC_TEXT = b'''on property:post.decrypt.modules=true
    setprop sys.aera.wlan.up 0
    start aera-wifi-prepare

on property:sys.aera.wlan.up=1
    setprop sys.aera.wlan.up 0
    start aera-wifi-prepare

on property:wifi.driver.ready=true
    mkdir /tmp/recovery 0777 root root
    mkdir /tmp/recovery/sockets 0777 root root
    start wpa_supplicant

service aera-wifi-prepare /system/bin/sh /system/bin/aera-wifi-prepare
    disabled
    oneshot
    seclabel u:r:recovery:s0
    user root
    group root system

service wpa_supplicant /system/bin/wpa_supplicant -Dnl80211 -iwlan0 -dd -O/tmp/recovery/sockets -c/vendor/etc/wifi/wpa_supplicant.conf
    disabled
    seclabel u:r:recovery:s0

service aera-wlan-ready /system/bin/sh -c "until test -e /sys/class/net/wlan0; do sleep 1; done; setprop wifi.driver.ready true; setprop ctl.start wpa_supplicant"
    disabled
    oneshot
    user root
    group root system
    seclabel u:r:recovery:s0
'''

WIFI_SCRIPT_TEXT = b'''#!/system/bin/sh
PATH=/system/bin:/sbin
export PATH
chmod 0755 /sbin/busybox 2>/dev/null
slot="$(getprop ro.boot.slot_suffix)"
logfile=/tmp/recovery.log
release="$(cat /proc/sys/kernel/osrelease 2>/dev/null)"
pack="/vendor/aera-network/modules/$release"

log() {
    echo "I:AERA-wifi: $*" >> "$logfile" 2>/dev/null
}

find_partition() {
    part="$1"
    for candidate in \
        "/dev/block/mapper/${part}${slot}" \
        "/dev/block/mapper/${part}_a" \
        "/dev/block/mapper/${part}_b"; do
        [ -b "$candidate" ] && { echo "$candidate"; return 0; }
    done
    return 1
}

mount_ro() {
    part="$1"
    target="$2"
    grep -q " ${target} " /proc/mounts && return 0
    source="$(find_partition "$part")" || return 1
    mount -t erofs -o ro "$source" "$target" 2>/dev/null || \
        mount -t ext4 -o ro,noload "$source" "$target" 2>/dev/null
}

load_module() {
    module_file="$1"
    name="$2"
    [ -e "/sys/module/$name" ] && return 0
    for path in \
        "$pack/$module_file" \
        "/system_dlkm/lib/modules/$module_file" \
        "/vendor_dlkm/lib/modules/$module_file"; do
        if [ -f "$path" ]; then
            if [ -x /sbin/busybox ]; then
                /sbin/busybox insmod "$path" 2>/dev/null
            else
                insmod "$path" 2>/dev/null
            fi
            if [ $? -eq 0 ] || [ -e "/sys/module/$name" ]; then
                log "module ready: $name"
                return 0
            fi
        fi
    done
    log "module unavailable: $name"
    return 1
}

log "start slot=${slot} release=${release}"
mkdir -p /tmp/recovery/sockets
chmod 0777 /tmp/recovery /tmp/recovery/sockets 2>/dev/null

if mount_ro odm /odm; then
    log "odm ready"
else
    log "odm mount unavailable"
fi

if ! grep -q ' /firmware ' /proc/mounts; then
    modem="/dev/block/bootdevice/by-name/modem${slot}"
    [ -b "$modem" ] || modem="/dev/block/by-name/modem${slot}"
    if [ -b "$modem" ]; then
        if mount -t vfat -o ro "$modem" /firmware 2>/dev/null; then
            log "modem firmware mounted"
        else
            log "modem firmware mount failed"
        fi
    else
        log "modem partition not found"
    fi
fi

if ! grep -q ' /vendor/firmware_mnt ' /proc/mounts && \
   grep -q ' /firmware ' /proc/mounts; then
    if mount -o bind /firmware /vendor/firmware_mnt 2>/dev/null; then
        log "firmware exposed at /vendor/firmware_mnt"
    else
        log "firmware bind failed"
    fi
fi

if [ -r "$pack/load-order.txt" ]; then
    log "module pack: $pack"
    while IFS='|' read -r module_file module_name; do
        [ -n "$module_name" ] || continue
        load_module "$module_file" "$module_name"
    done < "$pack/load-order.txt"
else
    log "no module pack for release $release"
fi
setprop sys.aera.network.ready 1
setprop ctl.start aera-cellular

if [ ! -e /sys/class/net/wlan0 ]; then
    node=/sys/bus/platform/drivers/cnss2/b0000000.qcom,cnss-kiwi/fs_ready
    attempt=0
    while [ ! -e "$node" ] && [ "$attempt" -lt 100 ]; do
        attempt=$((attempt + 1))
        sleep 0.1
    done
    if [ -e "$node" ]; then
        chmod 222 "$node" 2>/dev/null
        if echo 1 > "$node" 2>/dev/null; then
            log "wrote cnss-kiwi fs_ready"
        else
            log "failed to write cnss-kiwi fs_ready"
        fi
    else
        log "cnss-kiwi fs_ready node missing"
    fi
fi

setprop ctl.start aera-wlan-ready
'''

PROVIDER_WRAPPER_TEXT = b'''#!/system/bin/sh
exec /system/bin/aera-cellular-provider >>/tmp/recovery.log 2>&1
'''

TRANSLATIONS = {
    'zh_CN': {
        'SIM PIN verification failed': 'SIM PIN 验证失败',
        'PIN result unknown. Check SIM status before trying again':
            'PIN 结果未知，请检查 SIM 状态后重试',
        'Enter a 4 to 8 digit PIN for the selected SIM':
            '请输入所选 SIM 的 4 到 8 位 PIN 码',
        'This SIM cannot be identified. Enter its PIN without remembering it':
            '无法识别此 SIM。请输入 PIN 码（不会记住）',
        'Wait for the current SIM operation to finish':
            '等待当前 SIM 操作完成',
        'Could not forget SIM PIN': '无法清除 SIM PIN',
        'PIN request timed out. Check SIM status before trying again':
            'PIN 请求超时，请检查 SIM 状态后重试',
        'SIM state changed. Check the selected SIM and try again':
            'SIM 状态已变化，请检查所选 SIM 后重试',
        'SIM requires PUK. Unlock it in Android':
            'SIM 需要 PUK 码，请在 Android 中解锁',
    },
    'zh_TW': {
        'SIM PIN verification failed': 'SIM PIN 驗證失敗',
        'PIN result unknown. Check SIM status before trying again':
            'PIN 結果未知，請檢查 SIM 狀態後重試',
        'Enter a 4 to 8 digit PIN for the selected SIM':
            '請輸入所選 SIM 的 4 到 8 位 PIN 碼',
        'This SIM cannot be identified. Enter its PIN without remembering it':
            '無法識別此 SIM。請輸入 PIN 碼（不會記住）',
        'Wait for the current SIM operation to finish':
            '等待目前的 SIM 操作完成',
        'Could not forget SIM PIN': '無法清除 SIM PIN',
        'PIN request timed out. Check SIM status before trying again':
            'PIN 要求逾時，請檢查 SIM 狀態後重試',
        'SIM state changed. Check the selected SIM and try again':
            'SIM 狀態已變更，請檢查所選 SIM 後重試',
        'SIM requires PUK. Unlock it in Android':
            'SIM 需要 PUK 碼，請在 Android 中解鎖',
    },
}

TRANSLATIONS_EXTRA = {
    'zh_CN': {
        'Installed Android': '已安装的 Android',
        'Authorize a computer': '授权一台电脑',
        'Authorized computers': '已授权的电脑',
        'Choose adbkey.pub': '选择 adbkey.pub',
        'Enable Android ADB': '启用 Android ADB',
        'Restore previous ADB settings': '恢复之前的 ADB 设置',
        'These changes affect Android, not recovery.':
            '这些更改只影响 Android，不影响 Recovery。',
        'Import adbkey.pub, never the private adbkey.':
            '请导入 adbkey.pub，不要导入私钥 adbkey。',
        'File missing? Run adb start-server on the computer.':
            '找不到文件？请在电脑上运行 adb start-server。',
        'Existing computer authorizations are kept.':
            '保留现有的电脑授权。',
        'Enable Android ADB and authorize the selected key?':
            '启用 Android ADB 并授权所选密钥？',
        'Ready. Reboot Android, then run adb devices.':
            '准备就绪。重启 Android，然后运行 adb devices。',
        'Restore the saved Android ADB settings?':
            '恢复已保存的 Android ADB 设置？',
        'Requires readable Android data and working adbd.':
            '需要可读取的 Android 数据，且 adbd 正常工作。',
        'Enable USB debugging in the installed Android.':
            '请在已安装的 Android 系统中启用 USB 调试。',
        'Original files and permissions are backed up.':
            '已备份原始文件和权限。',
        'Kernel': '内核',
        'Add network': '添加网络',
        'Network name (SSID)': '网络名称（SSID）',
        'Security': '安全性',
        'Hidden network': '隐藏网络',
        'Show password': '显示密码',
        'Enter a network name of 1 to 32 bytes.':
            '请输入 1 到 32 字节的网络名称。',
        'Enter a password of 1 to 63 bytes.':
            '请输入 1 到 63 字节的密码。',
        'Use 8 to 63 password bytes or a 64-digit hexadecimal key.':
            '请使用 8 到 63 字节的密码，或 64 位十六进制密钥。',
        'Unsupported network security.': '不支持的网络安全性。',
        'Android Rescue': 'Android 救援',
        'Android ADB Rescue': 'Android ADB 救援',
    },
    'zh_TW': {
        'Installed Android': '已安裝的 Android',
        'Authorize a computer': '授權一台電腦',
        'Authorized computers': '已授權的電腦',
        'Choose adbkey.pub': '選擇 adbkey.pub',
        'Enable Android ADB': '啟用 Android ADB',
        'Restore previous ADB settings': '還原之前的 ADB 設定',
        'These changes affect Android, not recovery.':
            '這些變更只影響 Android，不影響 Recovery。',
        'Import adbkey.pub, never the private adbkey.':
            '請匯入 adbkey.pub，不要匯入私鑰 adbkey。',
        'File missing? Run adb start-server on the computer.':
            '找不到檔案？請在電腦上執行 adb start-server。',
        'Existing computer authorizations are kept.':
            '保留現有的電腦授權。',
        'Enable Android ADB and authorize the selected key?':
            '啟用 Android ADB 並授權所選金鑰？',
        'Ready. Reboot Android, then run adb devices.':
            '準備就緒。重新啟動 Android，然後執行 adb devices。',
        'Restore the saved Android ADB settings?':
            '還原已儲存的 Android ADB 設定？',
        'Requires readable Android data and working adbd.':
            '需要可讀取的 Android 資料，且 adbd 正常運作。',
        'Enable USB debugging in the installed Android.':
            '請在已安裝的 Android 系統中啟用 USB 偵錯。',
        'Original files and permissions are backed up.':
            '已備份原始檔案與權限。',
        'Kernel': '核心',
        'Add network': '新增網路',
        'Network name (SSID)': '網路名稱（SSID）',
        'Security': '安全性',
        'Hidden network': '隱藏網路',
        'Show password': '顯示密碼',
        'Enter a network name of 1 to 32 bytes.':
            '請輸入 1 到 32 位元組的網路名稱。',
        'Enter a password of 1 to 63 bytes.':
            '請輸入 1 到 63 位元組的密碼。',
        'Use 8 to 63 password bytes or a 64-digit hexadecimal key.':
            '請使用 8 到 63 位元組的密碼，或 64 位十六進位金鑰。',
        'Unsupported network security.': '不支援的網路安全性。',
        'Android Rescue': 'Android 救援',
        'Android ADB Rescue': 'Android ADB 救援',
    },
}


def enc_adrp(rd, target, pc):
    imm = ((target & ~0xfff) - (pc & ~0xfff)) >> 12
    require(-(1 << 20) <= imm < (1 << 20), 'adrp range')
    return 0x90000000 | ((imm & 3) << 29) | (((imm >> 2) & 0x7ffff) << 5) | rd


def enc_add(rd, rn, imm):
    require(0 <= imm < 4096, 'add immediate')
    return 0x91000000 | (imm << 10) | (rn << 5) | rd


def enc_movz_w(rd, imm):
    require(0 <= imm < 65536, 'movz immediate')
    return 0x52800000 | (imm << 5) | rd


def enc_movk_w(rd, imm, shift):
    require(shift in (0, 16), 'movk shift')
    require(0 <= imm < 65536, 'movk immediate')
    return 0x72a00000 | (shift << 21) | (imm << 5) | rd


def patch_word(main, off, old, new, label):
    current = struct.unpack_from('<I', main, off)[0]
    require(current == old, label + ' unexpected instruction at ' + hex(off))
    struct.pack_into('<I', main, off, new)


def patch_catalog(main):
    spec = importlib.util.spec_from_file_location(
        'aera_catalog_generator', HERE / 'i18n-src/generate_catalog.py')
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    catalog = json.loads((HERE / 'i18n-src/catalog.json').read_text())
    rows = catalog['strings']
    old_compressed, old_expanded = generator.pack_catalog(
        rows, sorted(rows), generator.LOCALES)
    require(len(old_compressed) == CATALOG_OLD_SIZE and
            old_expanded == CATALOG_OLD_EXPANDED, 'source catalog size drift')
    require(main[CATALOG_OFF:CATALOG_OFF + len(old_compressed)] == old_compressed,
            'embedded catalog mismatch')
    for mapping in (TRANSLATIONS, TRANSLATIONS_EXTRA):
        for language, entries in mapping.items():
            for key, translation in entries.items():
                require(key in rows, 'missing catalog key ' + key)
                current = rows[key].get(language)
                if current not in (None, key):
                    require('??' in current, 'unexpected existing translation ' + key)
                rows[key][language] = translation
    require(not any('??' in rows[key].get(language, '')
                    for language in ('zh_CN', 'zh_TW') for key in rows), 'catalog corruption remains')
    new_zlib, new_expanded = generator.pack_catalog(
        rows, sorted(rows), generator.LOCALES)
    new_raw = zlib.decompress(new_zlib)
    import zopfli.zlib
    new_compressed = zopfli.zlib.compress(new_raw)
    require(len(new_compressed) < len(old_compressed), 'new catalog is too large')
    require(zlib.decompress(new_compressed) == new_raw, 'new catalog roundtrip')
    require(new_raw.count(b'SIM PIN \xe9\xaa\x8c\xe8\xaf\x81\xe5\xa4\xb1\xe8\xb4\xa5') >= 1,
            'zh_CN translation missing')

    main[CATALOG_OFF:CATALOG_OFF + len(old_compressed)] = (
        new_compressed + b'\0' * (len(old_compressed) - len(new_compressed)))
    patch_word(main, 0x99ec38, enc_movz_w(9, CATALOG_OLD_SIZE & 0xffff),
               enc_movz_w(9, len(new_compressed) & 0xffff), 'catalog compressed low')
    patch_word(main, 0x99ec48, enc_movk_w(9, CATALOG_OLD_SIZE >> 16, 16),
               enc_movk_w(9, len(new_compressed) >> 16, 16), 'catalog compressed high')
    patch_word(main, 0x99eb48, enc_movz_w(8, CATALOG_OLD_EXPANDED & 0xffff),
               enc_movz_w(8, new_expanded & 0xffff), 'catalog expanded low A')
    patch_word(main, 0x99eb50, enc_movk_w(8, CATALOG_OLD_EXPANDED >> 16, 16),
               enc_movk_w(8, new_expanded >> 16, 16), 'catalog expanded high A')
    patch_word(main, 0x99eb7c, enc_movz_w(27, CATALOG_OLD_EXPANDED & 0xffff),
               enc_movz_w(27, new_expanded & 0xffff), 'catalog expanded low B')
    patch_word(main, 0x99eb88, enc_movk_w(27, CATALOG_OLD_EXPANDED >> 16, 16),
               enc_movk_w(27, new_expanded >> 16, 16), 'catalog expanded high B')
    patch_word(main, 0x99ec04, enc_add(19, 8, CATALOG_OLD_EXPANDED & 0xfff),
               enc_add(19, 8, new_expanded & 0xfff), 'catalog vector tail')
    return {
        'old_compressed': len(old_compressed),
        'old_expanded': old_expanded,
        'new_compressed': len(new_compressed),
        'new_expanded': new_expanded,
        'old_catalog_offset': CATALOG_OFF,
        'zh_cn_rows_fixed': len(TRANSLATIONS['zh_CN']) + len(TRANSLATIONS_EXTRA['zh_CN']),
        'zh_tw_rows_fixed': len(TRANSLATIONS['zh_TW']) + len(TRANSLATIONS_EXTRA['zh_TW']),
        'compressor': 'zopfli zlib',
    }


def patch_module_name(main):
    old = b'qca_cld3_peach_v2.ko'
    new = b'qca_cld3_kiwi_v2.ko'
    position = main.find(old)
    require(position >= 0 and main.count(old) == 1, 'module name count')
    start = main.rfind(b'\0', 0, position) + 1
    end = main.find(b'\0', position)
    require(start >= 0 and end > position, 'module string bounds')
    old_string = main[start:end]
    require(old_string.count(old) == 1, 'module string count')
    new_string = old_string.replace(old, new)
    require(len(new_string) < len(old_string), 'module replacement length')
    main[start:end + 1] = new_string + b'\0' + b'\0' * (len(old_string) - len(new_string))
    return {'offset': start, 'old': old_string.decode(), 'new': new_string.decode()}


def patch_default_language(main):
    require(main[EN_LITERAL:EN_LITERAL + 3] == b'en\0', 'English literal')
    require(main[ZH_CN_LITERAL:ZH_CN_LITERAL + 6] == b'zh_CN\0', 'zh_CN literal')
    for add in EARLY_LANG_ADDS:
        adrp = add - 4
        reg = struct.unpack_from('<I', main, add)[0] & 0x1f
        patch_word(main, adrp, enc_adrp(reg, 0x83000, adrp),
                   enc_adrp(reg, 0x72000, adrp), 'default language adrp ' + hex(add))
        patch_word(main, add, enc_add(reg, reg, 0x8d8),
                   enc_add(reg, reg, 0x241), 'default language add ' + hex(add))
    return {'references_patched': len(EARLY_LANG_ADDS),
            'default_language': 'zh_CN', 'literal_kept': 'en for language list'}


def put(e, ino, key, value, mode=None):
    if key in e:
        header = list(e[key][0])
        require(stat.S_ISREG(header[1]), 'not a regular file: ' + key)
    else:
        parent = str(Path(key).parent)
        if parent and parent != '.':
            current = ''
            for part in Path(parent).parts:
                current = str(Path(current) / part)
                if current not in e:
                    hd = [ino, 0o40755, 0, 0, 1, 0, 0, 0, 0, 0, 0,
                          len(current) + 1, 0]
                    e[current] = (hd, b'')
                    ino += 1
                require(stat.S_ISDIR(e[current][0][1]), 'not a directory: ' + current)
        header = [ino, 0o100644, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0]
        ino += 1
    if mode is not None:
        require(stat.S_IMODE(mode) in (0o644, 0o755, 0o640, 0o750, 0o700, 0o600),
                'mode ' + oct(mode))
        header[1] = stat.S_IFREG | mode
    header[6] = len(value)
    header[11] = len(key.encode()) + 1
    e[key] = (header, value)
    return ino


def module_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    require(TEST2.exists() and sha(TEST2.read_bytes()) == TEST2_SHA, 'Test2 changed')
    require(TEST2_INFO.get('name') == 'PLQ110-AERA-Test2', 'unexpected Test2 info')
    require(STOCK.exists() and sha(STOCK.read_bytes()) == STOCK_SHA, 'stock changed')
    nightly = HERE / 'nightly-recovery.img'
    require(nightly.exists() and sha(nightly.read_bytes()) == NIGHTLY_SHA, 'nightly changed')
    for name, digest in TOOLS.items():
        require(sha((AOSP / name).read_bytes()) == digest, name)
    base = TEST2.read_bytes()
    stock = STOCK.read_bytes()
    old = parse(ramdisk(base))
    e = dict(old)
    ino = max(header[0] for header, _ in e.values()) + 1
    info = {
        'name': 'PLQ110-AERA-' + VARIANT,
        'base': 'Test 2 plus official AERA nightly 1cabc509',
        'test2_sha256': TEST2_SHA,
        'nightly_sha256': NIGHTLY_SHA,
        'stock_sha256': STOCK_SHA,
        'hardware_tested': False,
        'providers': ['KernelSU', 'FinaSU 2.2.0', 'SukiSU Ultra'],
        'notes': ('WiFi kiwi and firmware fix; versioned OnePlus/UwU network module closures and shared firmware; ZSTD only; no kernel in recovery; OnePlus AK3 module space reserved; '
                  'diagnostic no-i18n build (Test2 catalog/default language retained)' if NO_I18N else
                  'WiFi kiwi and firmware fix; full Chinese catalog repair; versioned OnePlus/UwU network module closures and shared firmware; ZSTD only; no kernel in recovery; OnePlus AK3 module space reserved'),
    }
    require(NETWORK_MODULES.is_dir() and NETWORK_FIRMWARE_ODM.is_dir() and
            NETWORK_FIRMWARE_MODEM.is_dir(), 'network pack missing')
    required_modules = [
        'qca_cld3_kiwi_v2.ko', 'cfg80211.ko', 'cnss2.ko', 'cnss_nl.ko',
        'cnss_plat_ipc_qmi_svc.ko', 'cnss_prealloc.ko', 'cnss_utils.ko',
        'wlan_firmware_service.ko', 'gsim.ko', 'rmnet_core.ko', 'rmnet_ctl.ko',
        'rmnet_mem.ko', 'ipam.ko', 'ipanetm.ko',
    ]
    module_packs = {}
    for release in (ONEPLUS_RELEASE, UWU_RELEASE):
        directory = NETWORK_MODULES / release
        require(directory.is_dir(), 'network module release missing: ' + release)
        for name in required_modules:
            require((directory / name).is_file(), 'network module missing: ' + release + '/' + name)
        order_path = directory / 'load-order.txt'
        require(order_path.is_file(), 'network load order missing: ' + release)
        order = []
        for line in order_path.read_text().splitlines():
            if not line.strip():
                continue
            fields = line.split('|')
            require(len(fields) == 2, 'bad network load order line: ' + release)
            module_file, module_name = fields
            require(module_name, 'empty module name: ' + release)
            if module_file != 'rfkill.ko':
                require((directory / module_file).is_file(),
                        'network load-order file missing: ' + release + '/' + module_file)
            order.append((module_file, module_name))
        require(order, 'empty network load order: ' + release)
        module_files = sorted(p.name for p in directory.glob('*.ko'))
        module_packs[release] = {
            'release': release,
            'modules': len(module_files),
            'modules_bytes': sum(p.stat().st_size for p in directory.glob('*.ko')),
            'load_order_entries': len(order),
            'root_modules': required_modules,
            'rfkill_in_pack': (directory / 'rfkill.ko').is_file(),
        }
    for directory in (NETWORK_FIRMWARE_ODM, NETWORK_FIRMWARE_MODEM):
        require(any(directory.rglob('*.elf')) or any(directory.rglob('*.bin')) or
                any(directory.rglob('*.mdt')), 'network firmware missing: ' + str(directory))
    info['network_pack'] = {
        'kernel_packs': module_packs,
        'firmware_odm_files': sum(1 for p in NETWORK_FIRMWARE_ODM.rglob('*') if p.is_file()),
        'firmware_modem_files': sum(1 for p in NETWORK_FIRMWARE_MODEM.rglob('*') if p.is_file()),
        'rfkill_note': 'rfkill.ko is in system_dlkm, not vendor_dlkm; AERA loads it from the installed system_dlkm and the pack load order also tries that fallback.',
        'reserved': 'OnePlus AK3 kernel module set is reserved but not included.',
    }
    original_main = e[MAIN][1]
    main = bytearray(original_main)
    info['wifi_module'] = patch_module_name(main)
    if not NO_I18N:
        info['catalog'] = patch_catalog(main)
        info['language'] = patch_default_language(main)
    main = bytes(main)

    # Record the exact executable changes and reject anything else.
    expected_text = {}
    if not NO_I18N:
        for add in EARLY_LANG_ADDS:
            adrp = add - 4
            reg = struct.unpack_from('<I', main, add)[0] & 0x1f
            expected_text[adrp] = (enc_adrp(reg, 0x83000, adrp), enc_adrp(reg, 0x72000, adrp))
            expected_text[add] = (enc_add(reg, reg, 0x8d8), enc_add(reg, reg, 0x241))
        c = info['catalog']
        expected_text[0x99ec38] = (enc_movz_w(9, CATALOG_OLD_SIZE & 0xffff),
                                   enc_movz_w(9, c['new_compressed'] & 0xffff))
        expected_text[0x99ec48] = (enc_movk_w(9, CATALOG_OLD_SIZE >> 16, 16),
                                   enc_movk_w(9, c['new_compressed'] >> 16, 16))
        expected_text[0x99eb48] = (enc_movz_w(8, CATALOG_OLD_EXPANDED & 0xffff),
                                   enc_movz_w(8, c['new_expanded'] & 0xffff))
        expected_text[0x99eb50] = (enc_movk_w(8, CATALOG_OLD_EXPANDED >> 16, 16),
                                   enc_movk_w(8, c['new_expanded'] >> 16, 16))
        expected_text[0x99eb7c] = (enc_movz_w(27, CATALOG_OLD_EXPANDED & 0xffff),
                                   enc_movz_w(27, c['new_expanded'] & 0xffff))
        expected_text[0x99eb88] = (enc_movk_w(27, CATALOG_OLD_EXPANDED >> 16, 16),
                                   enc_movk_w(27, c['new_expanded'] >> 16, 16))
        expected_text[0x99ec04] = (enc_add(19, 8, CATALOG_OLD_EXPANDED & 0xfff),
                                   enc_add(19, 8, c['new_expanded'] & 0xfff))
    for off, (old_word, new_word) in expected_text.items():
        require(struct.unpack_from('<I', main, off)[0] == new_word,
                'expected main instruction ' + hex(off))
    for name, (section_off, section_size, flags) in sec(original_main).items():
        if not (flags & 4) or not section_size:
            continue
        before = original_main[section_off:section_off + section_size]
        after = main[section_off:section_off + section_size]
        if name == '.text':
            expected = bytearray(before)
            for off, (old_word, new_word) in expected_text.items():
                expected[off - section_off:off - section_off + 4] = struct.pack('<I', new_word)
            require(after == bytes(expected), 'unexpected main .text change')
        elif name == '.rodata':
            changed = [i for i in range(len(before)) if before[i] != after[i]]
            require(changed, 'missing .rodata modifications')
            allowed = (CATALOG_OFF, CATALOG_OFF + CATALOG_OLD_SIZE)
            module = info['wifi_module']
            require(all((a <= i < b) or (module['offset'] <= i < module['offset'] + len(module['old']) + 1)
                        for i in changed for a, b in [allowed]), '.rodata change outside allowed ranges')
        else:
            require(after == before, 'unexpected executable section change: ' + name)

    ino = put(e, ino, MAIN, main, 0o755)
    mode = stat.S_IMODE(e[WIFI_RC][0][1]) if WIFI_RC in e else 0o644
    ino = put(e, ino, WIFI_RC, WIFI_RC_TEXT, mode)
    ino = put(e, ino, WIFI_SCRIPT, WIFI_SCRIPT_TEXT, 0o755)

    for release_dir in sorted(p for p in NETWORK_MODULES.iterdir() if p.is_dir()):
        for path in sorted(release_dir.iterdir()):
            if path.is_file():
                key = f'{NETWORK_IMAGE_DIR}/modules/{release_dir.name}/{path.name}'
                ino = put(e, ino, key, path.read_bytes(), 0o644)
    for part, root in (('odm', NETWORK_FIRMWARE_ODM), ('modem', NETWORK_FIRMWARE_MODEM)):
        for path in sorted(root.rglob('*')):
            if path.is_file():
                key = f'{NETWORK_IMAGE_DIR}/firmware/{part}/' + str(path.relative_to(root))
                ino = put(e, ino, key, path.read_bytes(), 0o644)
    ino = put(e, ino, f'{NETWORK_IMAGE_DIR}/README.txt',
              (NETWORK_PACK / 'README.txt').read_bytes(), 0o644)

    ueventd = e[UEVENTD][1]
    ueventd_old = (b'firmware_directories /mnt/vendor/persist/copy/ /odm/etc/wifi/ '
                   b'/mnt/vendor/persist/ /vendor/firmware_mnt/image/')
    ueventd_new = (ueventd_old + b' /vendor/aera-network/firmware/odm/ '
                   b'/vendor/aera-network/firmware/modem/')
    require(ueventd.count(ueventd_old) == 1, 'ueventd firmware directories')
    ino = put(e, ino, UEVENTD, ueventd.replace(ueventd_old, ueventd_new), 0o644)

    init_rc = e[INITRC][1]
    init_old = b'service aera-cellular /system/bin/aera-cellular-provider\n'
    init_new = b'service aera-cellular /system/bin/aera-cellular-launch\n'
    require(init_rc.count(init_old) == 1, 'cellular service definition')
    ino = put(e, ino, INITRC, init_rc.replace(init_old, init_new), 0o644)
    ino = put(e, ino, PROVIDER_LAUNCH, PROVIDER_WRAPPER_TEXT, 0o755)

    prop = e[PROP][1]
    require(prop.count(b'ro.ktm.port=UNOFFICIAL-Test2\n') == 1, 'Test2 port property')
    prop_value = b'UNOFFICIAL-Test3-noi18n' if NO_I18N else b'UNOFFICIAL-Test3'
    prop = prop.replace(b'ro.ktm.port=UNOFFICIAL-Test2\n',
                        b'ro.ktm.port=' + prop_value + b'\n')
    ino = put(e, ino, PROP, prop)
    if NO_I18N:
        note = (b'PLQ110 / OnePlus Ace 6 / ktm: diagnostic build Test3-noi18n.\n'
                b'Base: AERA Test 2 + official nightly 1cabc509.\n'
                b'WiFi: target qca_cld3_kiwi_v2.ko and CNSS cnss-kiwi with modem firmware binding.\n'
                b'Language: Test 2 catalog and default language retained for diagnosis.\n'
                b'Network: OnePlus and UwU versioned module closures plus shared kiwi BDF/modem firmware.\n'
                b'Module packs select by /proc/sys/kernel/osrelease; rfkill comes from installed system_dlkm.\n'
                b'No kernel is included. Image uses ZSTD; Test 2 remains the LZ4 fallback; OnePlus AK3 space reserved.\n'
                b'Not an official Ace 6 release. Diagnostic build, not hardware-tested.\n')
    else:
        note = (b'PLQ110 / OnePlus Ace 6 / ktm: unofficial binary port Test 3.\n'
                b'Base: AERA Test 2 + official nightly 1cabc509.\n'
                b'WiFi: target qca_cld3_kiwi_v2.ko and CNSS cnss-kiwi with modem firmware binding.\n'
                b'Language: default zh_CN; 9 missing + 26 corrupted + 2 English feature-label catalog rows repaired.\n'
                b'Network: OnePlus and UwU versioned module closures plus shared kiwi BDF/modem firmware.\n'
                b'Module packs select by /proc/sys/kernel/osrelease; rfkill comes from installed system_dlkm.\n'
                b'No kernel is included. Image uses ZSTD; Test 2 remains the LZ4 fallback; OnePlus AK3 space reserved.\n'
                b'Not an official Ace 6 release. Not hardware-tested.\n')
    ino = put(e, ino, PORT_NOTE, note, 0o644)
    files_list = '.\n' + '\n'.join(sorted(e)) + '\n'
    ino = put(e, ino, 'ramdisk-files.txt', files_list.encode())
    manifest = b''.join(
        (sha(e[k][1]) + '  ./' + k + '\n').encode()
        for k in sorted(e)
        if k != 'ramdisk-files.sha256sum' and stat.S_ISREG(e[k][0][1])
    )
    ino = put(e, ino, 'ramdisk-files.sha256sum', manifest)

    a = pack(e)
    require(parse(a) == e, 'CPIO roundtrip')
    work = HERE / (VARIANT + '-work')
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    os.environ.update({'TMPDIR': str(work), 'PYTHONDONTWRITEBYTECODE': '1', 'LC_ALL': 'C'})

    def tool(name, *args):
        return sp.check_output(
            [sys.executable, '-B', str(AOSP / (name + '.py')), *map(str, args)],
            cwd=work, stderr=sp.STDOUT).decode()

    cpio_path = work / 'ramdisk.cpio'
    cpio_path.write_bytes(a)
    zstd_path = work / 'ramdisk.zst'
    sp.run(['/usr/bin/zstd', '-19', '-T1', '-q', '-f', str(cpio_path),
            '-o', str(zstd_path)], check=True)
    zstd_data = zstd_path.read_bytes()
    require(sp.run(['/usr/bin/zstd', '-d', '-q', '-c', str(zstd_path)],
                   check=True, stdout=sp.PIPE).stdout == a, 'zstd roundtrip')

    out = HERE / VARIANT
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    stock_osver = struct.unpack_from('<I', stock, 16)[0]
    major, minor, patch = stock_osver >> 25, (stock_osver >> 18) & 127, (stock_osver >> 11) & 127
    year, month = ((stock_osver >> 4) & 127) + 2000, stock_osver & 15
    rollback_index = struct.unpack_from(
        '>Q', stock, struct.unpack_from('>Q', stock, len(stock) - 44)[0] + 112)[0]
    avb_max = int(tool('avbtool', 'add_hash_footer', '--partition_size', len(stock),
                       '--calc_max_image_size'))

    variants = {}
    for label, filename, compressed, compression in [
        ('zstd', 'recovery.img', zstd_data, 'zstd'),
    ]:
        ram_path = work / ('ramdisk.' + compression)
        ram_path.write_bytes(compressed)
        image_path = out / filename
        tool('mkbootimg', '--header_version', '4', '--pagesize', '4096',
             '--os_version', f'{major}.{minor}.{patch}',
             '--os_patch_level', f'{year:04d}-{month:02d}-01',
             '--ramdisk', ram_path, '--output', image_path)
        unsigned = image_path.read_bytes()
        require(unsigned[:12] == stock[:12] and unsigned[16:4096] == stock[16:4096] and
                unsigned[4096:4096 + len(compressed)] == compressed,
                'boot image header/ramdisk ' + label)
        tool('avbtool', 'add_hash_footer', '--image', image_path,
             '--partition_name', 'recovery', '--partition_size', len(stock),
             '--hash_algorithm', 'sha256', '--algorithm', 'NONE',
             '--rollback_index', rollback_index, '--salt', sha(unsigned)[:32],
             '--prop',
             'com.android.build.recovery.fingerprint:aera/ktm/ktm:16/BP2A.250605.031.A2/Test3:eng/test-keys')
        final = image_path.read_bytes()
        require(len(final) == len(stock) and final[-64:-60] == b'AVBf', 'AVB image size ' + label)
        avb = tool('avbtool', 'info_image', '--image', image_path)
        verify = tool('avbtool', 'verify_image', '--image', image_path)
        require(re.search(r'Algorithm:\s+NONE', avb), 'AVB config ' + label)
        (out / ('avb-info-' + label + '.txt')).write_text(avb)
        (out / ('avb-verify-' + label + '.txt')).write_text(verify)
        unpack = work / ('unpack-' + label)
        boot_info = tool('unpack_bootimg', '--boot_img', image_path, '--out', unpack)
        (out / ('boot-info-' + label + '.txt')).write_text(boot_info)
        unpacked_ramdisk = (unpack / 'ramdisk').read_bytes()
        require(unpacked_ramdisk == compressed, 'unpack ramdisk ' + label)
        require(sp.run(['/usr/bin/zstd', '-d', '-q', '-c', str(unpack / 'ramdisk')],
                       check=True, stdout=sp.PIPE).stdout == a, 'zstd CPIO mismatch')
        variants[label] = {
            'file': filename,
            'compression': compression,
            'image_size': len(final),
            'image_sha256': sha(final),
            'unsigned_size': len(unsigned),
            'ramdisk_size': len(compressed),
            'ramdisk_sha256': sha(compressed),
            'ramdisk_expanded_size': len(a),
            'avb_algorithm': 'NONE',
        }
    source_changes = {
        'wifi_module_old': info['wifi_module']['old'],
        'wifi_module_new': info['wifi_module']['new'],
        'wifi_init': 'CNSS cnss-kiwi, modem firmware bind, runtime retrigger',
    }
    if not NO_I18N:
        source_changes.update({
            'default_language_refs': info['language']['references_patched'],
            'catalog_oldsize': [CATALOG_OLD_SIZE, CATALOG_OLD_EXPANDED],
            'catalog_newsize': [info['catalog']['new_compressed'],
                                info['catalog']['new_expanded']],
        })
    info.update({
        'variant': VARIANT,
        'diagnostic_no_i18n': NO_I18N,
        'entry_count': len(e),
        'ramdisk_expanded_size': len(a),
        'ramdisk_compression': {'primary': 'zstd', 'fallback': 'Test 2 LZ4'},
        'variants': variants,
        'primary': variants['zstd'],
        'fallback': 'Test 2 LZ4 image, kept separately.',
        'avb_max_payload': avb_max,
        'avb_image_headroom': avb_max - len(unsigned),
        'avb_rollback_index': rollback_index,
        'kernel_in_recovery': False,
        'kernel_note': 'Recovery images contain no kernel; adapted boot kernels are handled separately.',
        'oneplus_ak3_module_space_reserved': True,
        'hardware_files': 53,
        'security_files': 5,
        'changed_vs_test2': sorted(k for k in set(old) & set(e) if old[k] != e[k]),
        'added_vs_test2': sorted(k for k in set(e) - set(old)),
        'removed_vs_test2': sorted(k for k in set(old) - set(e)),
        'source_changes': source_changes,
    })
    info['image_sha256'] = variants['zstd']['image_sha256']
    info['ramdisk_size'] = variants['zstd']['ramdisk_size']
    (out / 'port.json').write_text(json.dumps(info, indent=2, ensure_ascii=False) + '\n')
    (out / 'SHA256SUMS').write_text(variants['zstd']['image_sha256'] + '  recovery.img\n')
    shutil.rmtree(work)
    print('ok', out, 'entries', len(e), 'zstd', variants['zstd']['ramdisk_size'])
    print('primary', variants['zstd']['image_sha256'])


if __name__ == '__main__':
    build()
