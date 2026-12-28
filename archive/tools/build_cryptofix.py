#!/usr/bin/env python3
"""Patch AERA's cold-boot FBE retry window and build Test2 cryptofix images."""
from pathlib import Path
import hashlib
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
MAIN = 'system/bin/recovery'
MANIFEST = 'ramdisk-files.sha256sum'
RETRY_ADDRS = (0x5e8c18, 0x5e8c28)
SLEEP_CALLS = (0x5e8c1c, 0x5e8c2c)
SLEEP_PLT = 0xc22c10


def enc_bl(pc, target):
    delta = target - pc
    require(delta % 4 == 0, 'BL alignment')
    imm = (delta >> 2) & 0x03ffffff
    return 0x94000000 | imm


def enc_mov_w0(imm):
    require(0 <= imm < 65536, 'mov immediate')
    return 0x52800000 | (imm << 5)


def patch_main(main):
    main = bytearray(main)
    expected = {
        0x5e8c18: 0x5280fa00,
        0x5e8c1c: 0x9418e60d,
        0x5e8c28: 0x5280fa00,
        0x5e8c2c: 0x9418e609,
    }
    for off, want in expected.items():
        got = struct.unpack_from('<I', main, off)[0]
        require(got == want, 'unexpected FBE retry instruction at ' + hex(off) + ': ' + hex(got))
    for off in RETRY_ADDRS:
        struct.pack_into('<I', main, off, enc_mov_w0(2))
    for off in SLEEP_CALLS:
        struct.pack_into('<I', main, off, enc_bl(off, SLEEP_PLT))
    return bytes(main)


def refresh_manifest(e):
    manifest = b''.join(
        (sha(e[k][1]) + '  ./' + k + '\n').encode()
        for k in sorted(e)
        if k != MANIFEST and (e[k][0][1] & 0o170000) == 0o100000
    )
    old_header, old_data = e[MANIFEST]
    require(len(manifest) == len(old_data), 'manifest size changed')
    e[MANIFEST] = (old_header, manifest)


def build_variant(label, compress):
    test2 = TEST2.read_bytes()
    info2 = json.loads((HERE / 'Test2/port.json').read_text())
    require(sha(test2) == info2['image_sha256'], 'Test2 sha')
    cpio = ramdisk(test2)
    e = parse(cpio)
    require(len(e) == info2['entry_count'], 'Test2 entry count')
    main = e[MAIN][1]
    patched = patch_main(main)
    e[MAIN] = (e[MAIN][0], patched)
    refresh_manifest(e)
    a = pack(e)
    require(parse(a) == e, 'CPIO roundtrip')

    stock = STOCK.read_bytes()
    osver = struct.unpack_from('<I', stock, 16)[0]
    major, minor, patch = osver >> 25, (osver >> 18) & 127, (osver >> 11) & 127
    year, month = ((osver >> 4) & 127) + 2000, osver & 15
    rollback = info2['avb_rollback_index']
    out = HERE / label
    if out.exists():
        shutil.rmtree(out)
    out.mkdir()
    work = HERE / (label + '-work')
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()

    def tool(name, *args):
        return subprocess.check_output(
            [sys.executable, '-B', str(b.AOSP / (name + '.py')), *map(str, args)],
            cwd=work, stderr=subprocess.STDOUT).decode()

    if compress == 'lz4':
        compressed = roundtrip(a, 12)
    else:
        cpio_path = work / 'ramdisk.cpio'
        cpio_path.write_bytes(a)
        zpath = work / 'ramdisk.zst'
        subprocess.run(['/usr/bin/zstd', '-19', '-T1', '-q', '-f', str(cpio_path), '-o', str(zpath)],
                       check=True)
        compressed = zpath.read_bytes()
        require(subprocess.run(['/usr/bin/zstd', '-d', '-q', '-c', str(zpath)],
                               check=True, stdout=subprocess.PIPE).stdout == a, 'zstd roundtrip')
    ram = work / ('ramdisk.' + compress)
    ram.write_bytes(compressed)
    img = out / 'recovery.img'
    tool('mkbootimg', '--header_version', '4', '--pagesize', '4096',
         '--os_version', f'{major}.{minor}.{patch}',
         '--os_patch_level', f'{year:04d}-{month:02d}-01',
         '--ramdisk', ram, '--output', img)
    unsigned = img.read_bytes()
    require(unsigned[:12] == test2[:12], 'boot magic')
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
        'name': 'PLQ110-AERA-' + label,
        'base': 'AERA Test 2, cryptofix only',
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
        'cryptofix': {
            'reason': 'Cold-boot FBE decrypt_DE failed before aera-crypto-prepare/eSE consumers were ready; second recovery entry worked.',
            'change': 'FBE retry wait: usleep(2000) x2 -> sleep(2) x2 in system/bin/recovery; retry count remains 3.',
            'instructions': {
                '0x5e8c18': 'mov w0,#2',
                '0x5e8c1c': 'bl sleep@plt',
                '0x5e8c28': 'mov w0,#2',
                '0x5e8c2c': 'bl sleep@plt',
            },
        },
        'network': 'Test 2 behavior unchanged (network broken).',
        'fina_su': '2.2.0, unchanged in this build.',
    }
    (out / 'port.json').write_text(json.dumps(info, indent=2, ensure_ascii=False) + '\n')
    (out / 'SHA256SUMS').write_text(info['image_sha256'] + '  recovery.img\n')
    shutil.rmtree(work)
    print('ok', out, 'sha', info['image_sha256'], 'ramdisk', len(compressed))


def main():
    build_variant('Test2-cryptofix', 'lz4')
    build_variant('Test2-zstd-cryptofix', 'zstd')


if __name__ == '__main__':
    main()
