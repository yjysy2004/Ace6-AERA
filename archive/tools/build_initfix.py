#!/usr/bin/env python3
"""Fix first-boot FBE timing by starting eSE consumers before /data decryption."""
from pathlib import Path
import json
import shutil
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE / '阶段04'))
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(HERE))
from build_test1 import parse, pack, roundtrip  # noqa: E402
from inspect_ktm import require, sha, ramdisk  # noqa: E402
import build_test3 as b  # noqa: E402

TEST2 = HERE / 'Test2/recovery.img'
STOCK = Path('/storage/emulated/0/镜像/recovery.img')
MANIFEST = 'ramdisk-files.sha256sum'
PREP_RC = 'init.recovery.qcom.rc'
PREP_SCRIPT = 'vendor/bin/aera-crypto-prepare'


def put_file(e, key, data):
    header = e[key][0].copy()
    header[6] = len(data)
    e[key] = (header, data)


def refresh_manifest(e):
    manifest = b''.join(
        (sha(e[k][1]) + '  ./' + k + '\n').encode()
        for k in sorted(e)
        if k != MANIFEST and (e[k][0][1] & 0o170000) == 0o100000
    )
    header, old = e[MANIFEST]
    require(len(manifest) == len(old), 'manifest size changed')
    e[MANIFEST] = (header, manifest)


def main():
    test2 = TEST2.read_bytes()
    info2 = json.loads((HERE / 'Test2/port.json').read_text())
    require(sha(test2) == info2['image_sha256'], 'Test2 sha')
    cpio = ramdisk(test2)
    e = parse(cpio)
    require(len(e) == info2['entry_count'], 'entry count')

    rc = e[PREP_RC][1]
    old = b"on property:crypto.ready=1\n    start aera-crypto-prepare\n"
    new = (b"on property:vendor.aera.crypto.firmware_ready=1\n"
           b"    start aera-crypto-prepare\n"
           b"on property:crypto.ready=1\n"
           b"    start aera-crypto-prepare\n")
    require(rc.count(old) == 1, 'crypto.ready trigger')
    put_file(e, PREP_RC, rc.replace(old, new))

    script = e[PREP_SCRIPT][1]
    old_loop = b"while mounted /vendor || ! mounted /data || [ ! -d /data/system_de ]; do"
    new_loop = b"while mounted /vendor; do"
    require(script.count(old_loop) == 1, 'crypto wait condition')
    put_file(e, PREP_SCRIPT, script.replace(old_loop, new_loop))
    refresh_manifest(e)

    e_main = e['system/bin/recovery']
    require(e_main[1] == parse(ramdisk(test2))['system/bin/recovery'][1], 'main changed')

    a = pack(e)
    require(parse(a) == e, 'CPIO roundtrip')
    stock = STOCK.read_bytes()
    osver = struct.unpack_from('<I', stock, 16)[0]
    major, minor, patch = osver >> 25, (osver >> 18) & 127, (osver >> 11) & 127
    year, month = ((osver >> 4) & 127) + 2000, osver & 15
    rollback = info2['avb_rollback_index']
    out = HERE / 'Test2-initfix'
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    work = HERE / 'Test2-initfix-work'
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()

    def tool(name, *args):
        return subprocess.check_output(
            [sys.executable, '-B', str(b.AOSP / (name + '.py')), *map(str, args)],
            cwd=work, stderr=subprocess.STDOUT).decode()

    compressed = roundtrip(a, 12)
    ram = work / 'ramdisk.lz4'
    ram.write_bytes(compressed)
    img = out / 'recovery.img'
    tool('mkbootimg', '--header_version', '4', '--pagesize', '4096',
         '--os_version', f'{major}.{minor}.{patch}',
         '--os_patch_level', f'{year:04d}-{month:02d}-01',
         '--ramdisk', ram, '--output', img)
    unsigned = img.read_bytes()
    avb_max = int(tool('avbtool', 'add_hash_footer', '--partition_size', len(stock),
                       '--calc_max_image_size'))
    tool('avbtool', 'add_hash_footer', '--image', img,
         '--partition_name', 'recovery', '--partition_size', len(stock),
         '--hash_algorithm', 'sha256', '--algorithm', 'NONE',
         '--rollback_index', rollback, '--salt', sha(unsigned)[:32],
         '--prop',
         'com.android.build.recovery.fingerprint:aera/ktm/ktm:16/BP2A.250605.031.A2/Test2:eng/test-keys')
    final = img.read_bytes()
    require(len(final) == len(stock) and final[-64:-60] == b'AVBf', 'AVB footer')
    avb_info = tool('avbtool', 'info_image', '--image', img)
    avb_verify = tool('avbtool', 'verify_image', '--image', img)
    require('Successfully verified' in avb_verify, 'AVB verify')
    boot_info = tool('unpack_bootimg', '--boot_img', img, '--out', work / 'unpack')
    require(struct.unpack_from('<I', final, 8)[0] == 0, 'kernel in recovery')
    (out / 'avb-info.txt').write_text(avb_info)
    (out / 'avb-verify.txt').write_text(avb_verify)
    (out / 'boot-info.txt').write_text(boot_info)
    info = {
        'name': 'PLQ110-AERA-Test2-initfix',
        'base': 'AERA Test 2, init-startup ordering fix only',
        'test2_sha256': info2['image_sha256'],
        'image_sha256': sha(final),
        'image_size': len(final),
        'unsigned_size': len(unsigned),
        'ramdisk_size': len(compressed),
        'ramdisk_expanded_size': len(a),
        'entry_count': len(e),
        'avb_algorithm': 'NONE',
        'avb_rollback_index': rollback,
        'avb_max_payload': avb_max,
        'kernel_in_recovery': False,
        'hardware_tested': False,
        'initfix': {
            'reason': 'FBE decrypt_DE can fail before secure_element/eSE consumers start; the consumers waited for /data mounted and for crypto.ready.',
            'change': 'Start aera-crypto-prepare on vendor.aera.crypto.firmware_ready=1; keep crypto.ready as fallback; remove the /data wait so eSE consumers can initialize before Android data decryption.',
            'no_main_patch': True,
            'no_sleep_patch': True,
        },
        'network': 'Test 2 network behavior unchanged (network broken).',
        'fina_su': '2.2.0, unchanged in this build.',
    }
    (out / 'port.json').write_text(json.dumps(info, indent=2, ensure_ascii=False) + '\n')
    (out / 'SHA256SUMS').write_text(info['image_sha256'] + '  recovery.img\n')
    shutil.rmtree(work)
    print('ok', out, 'sha', info['image_sha256'], 'ramdisk', len(compressed))


if __name__ == '__main__':
    main()
