#!/usr/bin/env python3
"""Keep the Test2 /data wait and add an eSE-ready barrier at the FBE retry calls."""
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
LIB = 'system/lib64/libaera_ese_wait.so'
RC_FILES = ('init.recovery.service.rc', 'system/etc/init/hw/init.rc')
SERVICE = (b"service recovery /system/bin/recovery\n"
           b"    socket recovery stream 422 system system\n"
           b"    seclabel u:r:recovery:s0\n"
           b"    user root\n")
SERVICE_PRELOAD = (b"service recovery /system/bin/recovery\n"
                   b"    socket recovery stream 422 system system\n"
                   b"    seclabel u:r:recovery:s0\n"
                   b"    user root\n"
                   b"    setenv LD_PRELOAD /system/lib64/libaera_ese_wait.so\n")


def put_file(e, key, data, ino):
    if key in e:
        header = e[key][0].copy()
    else:
        header = [ino, 0o100644, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(key) + 1, 0]
    header[6] = len(data)
    e[key] = (header, data)


def refresh_manifest(e):
    manifest = b''.join(
        (sha(e[k][1]) + '  ./' + k + '\n').encode()
        for k in sorted(e)
        if k != MANIFEST and (e[k][0][1] & 0o170000) == 0o100000
    )
    header, old = e[MANIFEST]
    header = header.copy()
    header[6] = len(manifest)
    e[MANIFEST] = (header, manifest)


def main():
    test2 = TEST2.read_bytes()
    info2 = json.loads((HERE / 'Test2/port.json').read_text())
    require(sha(test2) == info2['image_sha256'], 'Test2 sha')
    original = ramdisk(test2)
    e = parse(original)
    original_entries = parse(original)

    require('vendor.secure_element' in original.decode(errors='ignore'), 'eSE prerequisite missing')
    for name in RC_FILES:
        rc = e[name][1]
        require(rc.count(SERVICE) == 1, 'recovery service not unique: ' + name)
        put_file(e, name, rc.replace(SERVICE, SERVICE_PRELOAD), 0)

    library = (HERE / 'ese_wait/libaera_ese_wait.so').read_bytes()
    ino = max(header[0] for header, _ in e.values()) + 1
    put_file(e, LIB, library, ino)
    refresh_manifest(e)

    # The original upstream wait and both retry points must remain intact.
    require(e['system/bin/recovery'][1] == original_entries['system/bin/recovery'][1], 'main changed')
    require(e['vendor/bin/aera-crypto-prepare'][1] == original_entries['vendor/bin/aera-crypto-prepare'][1],
            'crypto prepare changed')
    require(b"while mounted /vendor || ! mounted /data || [ ! -d /data/system_de ]; do" in
            e['vendor/bin/aera-crypto-prepare'][1], 'data wait removed')
    require(e['init.recovery.qcom.rc'][1] == original_entries['init.recovery.qcom.rc'][1],
            'init trigger changed')

    a = pack(e)
    require(parse(a) == e, 'CPIO roundtrip')
    stock = STOCK.read_bytes()
    osver = struct.unpack_from('<I', stock, 16)[0]
    major, minor, patch = osver >> 25, (osver >> 18) & 127, (osver >> 11) & 127
    year, month = ((osver >> 4) & 127) + 2000, osver & 15
    rollback = info2['avb_rollback_index']
    out = HERE / 'Test2-ese-barrier'
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    work = HERE / 'Test2-ese-barrier-work'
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
        'name': 'PLQ110-AERA-Test2-ese-barrier',
        'base': 'AERA Test 2, eSE readiness barrier at FBE retry',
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
        'data_wait': 'retained',
        'barrier': 'LD_PRELOAD libaera_ese_wait.so; only usleep calls at 0x5e8c1c/0x5e8c2c wait for eSE',
        'main_sha256': sha(e['system/bin/recovery'][1]),
        'library_sha256': sha(library),
        'network': 'Test 2 network behavior unchanged (network broken).',
        'fina_su': '2.2.0, unchanged in this build.',
    }
    (out / 'port.json').write_text(json.dumps(info, indent=2, ensure_ascii=False) + '\n')
    (out / 'SHA256SUMS').write_text(info['image_sha256'] + '  recovery.img\n')
    shutil.rmtree(work)
    print('ok', out, 'sha', info['image_sha256'], 'ramdisk', len(compressed))


if __name__ == '__main__':
    main()
