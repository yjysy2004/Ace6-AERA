#!/usr/bin/env python3
"""Independent verification of the built Test 3 recovery image."""
from pathlib import Path
import importlib.util
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE / '阶段04'))
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(HERE))
from inspect_ktm import require, sha, ramdisk  # noqa: E402
from build_test1 import parse  # noqa: E402
import build_test3 as b  # noqa: E402


def parse_catalog(raw):
    require(raw[:8] == b'AERACAT1', 'catalog magic')
    nloc, nkeys, pool_len = struct.unpack_from('<III', raw, 8)
    table_count = nloc + nkeys + nloc * nkeys
    table = struct.unpack_from(f'<{table_count}I', raw, 20)
    pool = raw[20 + table_count * 4:]

    def string_at(offset):
        end = pool.index(0, offset)
        return pool[offset:end].decode('utf-8')

    languages = [string_at(x) for x in table[:nloc]]
    keys = [string_at(x) for x in table[nloc:nloc + nkeys]]
    values = {}
    base = nloc + nkeys
    for i, key in enumerate(keys):
        values[key] = {
            language: string_at(table[base + i * nloc + j])
            for j, language in enumerate(languages)
        }
    require(len(pool) == pool_len, 'catalog pool length')
    return languages, keys, values


def adrp_target(main, add_off):
    adrp = struct.unpack_from('<I', main, add_off - 4)[0]
    add = struct.unpack_from('<I', main, add_off)[0]
    require(adrp & 0x9f000000 == 0x90000000, 'expected ADRP at ' + hex(add_off - 4))
    require(add & 0xffc00000 == 0x91000000, 'expected ADD at ' + hex(add_off))
    immlo = (adrp >> 29) & 3
    immhi = (adrp >> 5) & 0x7ffff
    imm = (immhi << 2) | immlo
    if imm & (1 << 20):
        imm -= 1 << 21
    page = (add_off & ~0xfff) + (imm << 12)
    low = (add >> 10) & 0xfff
    return page + low


def find_tools(*names):
    e = '/usr/bin'
    return [Path(e) / n for n in names]


def main():
    out = HERE / 'Test3'
    image_path = out / 'recovery.img'
    info = json.loads((out / 'port.json').read_text())
    test2 = json.loads((HERE / 'Test2/port.json').read_text())

    require(image_path.is_file(), 'missing recovery.img')
    image = image_path.read_bytes()
    require(len(image) == 104857600, 'image size')
    require(image[:8] == b'ANDROID!', 'boot magic')
    require(sha(image) == info['image_sha256'], 'image sha vs port.json')
    require((out / 'SHA256SUMS').read_text().strip() ==
            info['image_sha256'] + '  recovery.img', 'SHA256SUMS')
    require(not (out / 'recovery-gzip.img').exists(), 'unexpected gzip image')
    require(sha((HERE / 'Test2/recovery.img').read_bytes()) == test2['image_sha256'],
            'Test2 image changed')

    kernel_size, ramdisk_size, os_size, header_size = struct.unpack_from('<4I', image, 8)
    require(kernel_size == 0, 'recovery contains a kernel')
    require(ramdisk_size == info['variants']['zstd']['ramdisk_size'], 'ramdisk header size')
    require(b'AVBf' in image[-64:], 'missing AVB footer')
    avb = subprocess.run(
        [sys.executable, '-B', str(b.AOSP / 'avbtool.py'),
         'verify_image', '--image', str(image_path)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    require(avb.returncode == 0 and 'Successfully verified' in avb.stdout, 'AVB verify')

    compressed = image[4096:4096 + ramdisk_size]
    require(sha(compressed) == info['variants']['zstd']['ramdisk_sha256'], 'ramdisk sha')
    cpio = subprocess.run(
        ['/usr/bin/zstd', '-d', '-q', '-c'], input=compressed,
        stdout=subprocess.PIPE, check=True).stdout
    require(len(cpio) == info['ramdisk_expanded_size'], 'ramdisk expanded size')
    e = parse(cpio)
    require(len(e) == info['entry_count'], 'entry count')
    # Count embedded modules and compare every module byte-for-byte with the pack.
    for release in (b.ONEPLUS_RELEASE, b.UWU_RELEASE):
        prefix = f'{b.NETWORK_IMAGE_DIR}/modules/{release}/'
        expected = sorted(p.name for p in (b.NETWORK_MODULES / release).glob('*.ko'))
        embedded = sorted(k[len(prefix):] for k in e if k.startswith(prefix) and k.endswith('.ko'))
        require(embedded == expected, 'embedded module list ' + release)
        for name in expected:
            require(e[prefix + name][1] == (b.NETWORK_MODULES / release / name).read_bytes(),
                    'module bytes ' + release + '/' + name)
        order = e[prefix + 'load-order.txt'][1].decode()
        require(order == (b.NETWORK_MODULES / release / 'load-order.txt').read_text(),
                'load order ' + release)
        require('rfkill.ko|rfkill' in order, 'rfkill fallback for ' + release)
        require('rfkill.ko' not in expected, 'rfkill unexpectedly in vendor pack ' + release)
        for root in ('qca_cld3_kiwi_v2.ko', 'cfg80211.ko', 'cnss2.ko', 'ipam.ko',
                     'rmnet_core.ko', 'rmnet_ctl.ko', 'rmnet_mem.ko', 'ipanetm.ko'):
            require(root in embedded, 'root module absent ' + release + '/' + root)

    for part, root in (('odm', b.NETWORK_FIRMWARE_ODM), ('modem', b.NETWORK_FIRMWARE_MODEM)):
        for path in root.rglob('*'):
            if path.is_file():
                key = f'{b.NETWORK_IMAGE_DIR}/firmware/{part}/' + str(path.relative_to(root))
                require(key in e and e[key][1] == path.read_bytes(), 'firmware ' + key)

    wifi_script = e[b.WIFI_SCRIPT][1]
    require(e[b.WIFI_SCRIPT][0][1] & 0o777 == 0o755, 'wifi script mode')
    require(b'release="$(cat /proc/sys/kernel/osrelease' in wifi_script, 'release selector')
    require(b'$pack/load-order.txt' in wifi_script, 'load-order use')
    require(b'cnss-kiwi/fs_ready' in wifi_script, 'kiwi fs_ready path')
    require(b'ctl.start aera-cellular' in wifi_script, 'cellular launch')
    syntax = subprocess.run(['/bin/sh', '-n'], input=wifi_script, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    require(syntax.returncode == 0, 'wifi script syntax: ' + syntax.stdout.decode())

    wifi_rc = e[b.WIFI_RC][1]
    require(b'post.decrypt.modules=true' in wifi_rc, 'wifi rc trigger')
    require(b'wpa_supplicant' in wifi_rc, 'wifi rc wpa service')
    init_rc = e[b.INITRC][1]
    require(b'service aera-cellular /system/bin/aera-cellular-launch\n' in init_rc,
            'cellular service wrapper')
    wrapper = e[b.PROVIDER_LAUNCH][1]
    require(wrapper.startswith(b'#!/system/bin/sh\n'), 'provider wrapper shebang')
    require(b'aera-cellular-provider' in wrapper and b'2>&1' in wrapper, 'provider wrapper')
    require(e[b.PROVIDER_LAUNCH][0][1] & 0o777 == 0o755, 'provider wrapper mode')
    prop = e[b.PROP][1]
    require(b'ro.ktm.port=UNOFFICIAL-Test3\n' in prop, 'Test3 prop')
    note = e[b.PORT_NOTE][1]
    require(b'ZSTD' in note and b'OnePlus AK3' in note, 'port note')
    ueventd = e[b.UEVENTD][1]
    require(b'/vendor/aera-network/firmware/odm/' in ueventd and
            b'/vendor/aera-network/firmware/modem/' in ueventd, 'ueventd firmware dirs')

    main_bin = e[b.MAIN][1]
    require(b'qca_cld3_kiwi_v2.ko' in main_bin, 'kiwi module in main')
    require(b'qca_cld3_peach_v2.ko' not in main_bin, 'peach module still in main')
    require(len(b.EARLY_LANG_ADDS) == 11, 'language reference count')
    for add in b.EARLY_LANG_ADDS:
        require(adrp_target(main_bin, add) == b.ZH_CN_LITERAL, 'language target ' + hex(add))

    cat_len = info['catalog']['new_compressed']
    new_raw = zlib.decompress(main_bin[b.CATALOG_OFF:b.CATALOG_OFF + cat_len])
    require(len(new_raw) == info['catalog']['new_expanded'], 'catalog expanded size')
    languages, keys, values = parse_catalog(new_raw)
    require('zh_CN' in languages and 'zh_TW' in languages, 'catalog languages')
    for language in ('zh_CN', 'zh_TW'):
        bad = [k for k in keys if '??' in values[k][language]]
        require(not bad, 'question-mark translations remain in ' + language)
    changed = {'zh_CN': 0, 'zh_TW': 0}
    for mapping in (b.TRANSLATIONS, b.TRANSLATIONS_EXTRA):
        for language, entries in mapping.items():
            for key, expected in entries.items():
                require(key in values, 'translation key absent: ' + key)
                require(values[key][language] == expected,
                        'translation value mismatch: ' + language + '/' + key)
    old_raw = zlib.decompress(
        parse_packed_test2_main()[b.CATALOG_OFF:b.CATALOG_OFF + b.CATALOG_OLD_SIZE])
    _, old_keys, old_values = parse_catalog(old_raw)
    require(set(keys) == set(old_keys), 'catalog key set drift')
    for language in ('zh_CN', 'zh_TW'):
        changed[language] = sum(old_values[k].get(language) != values[k].get(language)
                                for k in keys)
    require(changed == {'zh_CN': 37, 'zh_TW': 37}, 'expected 37 repaired rows: ' + repr(changed))

    require(info['kernel_in_recovery'] is False, 'kernel flag')
    require(info['oneplus_ak3_module_space_reserved'] is True, 'OnePlus AK3 reserve flag')
    require(info['avb_image_headroom'] == info['avb_max_payload'] -
            info['variants']['zstd']['unsigned_size'], 'headroom math')
    require(info['avb_image_headroom'] > 0, 'negative headroom')
    print('verified Test3:', info['image_sha256'])
    print('ramdisk zstd', ramdisk_size, 'modules',
          info['network_pack']['kernel_packs'][b.ONEPLUS_RELEASE]['modules'],
          '/', info['network_pack']['kernel_packs'][b.UWU_RELEASE]['modules'],
          'headroom', info['avb_image_headroom'])
    print('catalog rows fixed', changed, 'language refs', len(b.EARLY_LANG_ADDS))


def parse_packed_test2_main():
    image = (HERE / 'Test2/recovery.img').read_bytes()
    e = parse(ramdisk(image))
    return e[b.MAIN][1]


if __name__ == '__main__':
    main()
