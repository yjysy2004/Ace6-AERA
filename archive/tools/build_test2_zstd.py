#!/usr/bin/env python3
"""Make a ZSTD-only recompression of AERA Test 2, leaving its CPIO unchanged."""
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
from build_test1 import parse  # noqa: E402
from inspect_ktm import require, sha, ramdisk  # noqa: E402
import build_test3 as b  # noqa: E402

STOCK = Path('/storage/emulated/0/镜像/recovery.img')
TEST2 = HERE / 'Test2/recovery.img'
OUT = HERE / 'Test2-zstd'


def main():
    test2 = TEST2.read_bytes()
    require(len(test2) == 104857600 and test2[:8] == b'ANDROID!', 'Test2 image')
    info2 = json.loads((HERE / 'Test2/port.json').read_text())
    require(sha(test2) == info2['image_sha256'], 'Test2 sha')
    cpio = ramdisk(test2)
    entries = parse(cpio)
    require(len(entries) == info2['entry_count'], 'Test2 entry count')
    stock = STOCK.read_bytes()
    stock_osver = struct.unpack_from('<I', stock, 16)[0]
    major, minor, patch = stock_osver >> 25, (stock_osver >> 18) & 127, (stock_osver >> 11) & 127
    year, month = ((stock_osver >> 4) & 127) + 2000, stock_osver & 15
    rollback_index = struct.unpack_from(
        '>Q', stock, struct.unpack_from('>Q', stock, len(stock) - 44)[0] + 112)[0]

    work = HERE / 'Test2-zstd-work'
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    cpio_path = work / 'ramdisk.cpio'
    cpio_path.write_bytes(cpio)

    def tool(name, *args):
        return subprocess.check_output(
            [sys.executable, '-B', str(b.AOSP / (name + '.py')), *map(str, args)],
            cwd=work, stderr=subprocess.STDOUT).decode()

    zstd_path = work / 'ramdisk.zst'
    subprocess.run(['/usr/bin/zstd', '-19', '-T1', '-q', '-f', str(cpio_path),
                    '-o', str(zstd_path)], check=True)
    zstd_data = zstd_path.read_bytes()
    require(subprocess.run(['/usr/bin/zstd', '-d', '-q', '-c', str(zstd_path)],
                           check=True, stdout=subprocess.PIPE).stdout == cpio,
            'zstd CPIO roundtrip')
    require(parse(subprocess.run(['/usr/bin/zstd', '-d', '-q', '-c', str(zstd_path)],
                                 check=True, stdout=subprocess.PIPE).stdout) == entries,
            'ZSTD content equals Test2')
    avb_max = int(tool('avbtool', 'add_hash_footer', '--partition_size', len(stock),
                       '--calc_max_image_size'))

    unsigned_path = work / 'unsigned.img'
    tool('mkbootimg', '--header_version', '4', '--pagesize', '4096',
         '--os_version', f'{major}.{minor}.{patch}',
         '--os_patch_level', f'{year:04d}-{month:02d}-01',
         '--ramdisk', zstd_path, '--output', unsigned_path)
    unsigned = unsigned_path.read_bytes()
    require(unsigned[:12] == test2[:12], 'boot magic')
    require(unsigned[4096:4096 + len(zstd_data)] == zstd_data, 'ramdisk in boot image')

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    image_path = OUT / 'recovery.img'
    shutil.copyfile(unsigned_path, image_path)
    tool('avbtool', 'add_hash_footer', '--image', image_path,
         '--partition_name', 'recovery', '--partition_size', len(stock),
         '--hash_algorithm', 'sha256', '--algorithm', 'NONE',
         '--rollback_index', rollback_index, '--salt', sha(unsigned)[:32],
         '--prop',
         'com.android.build.recovery.fingerprint:aera/ktm/ktm:16/BP2A.250605.031.A2/Test2:eng/test-keys')
    final = image_path.read_bytes()
    require(len(final) == len(stock) and final[-64:-60] == b'AVBf', 'AVB footer')
    avb_info = tool('avbtool', 'info_image', '--image', image_path)
    avb_verify = tool('avbtool', 'verify_image', '--image', image_path)
    require('Algorithm:                NONE' in avb_info, 'AVB algorithm')
    require('Successfully verified' in avb_verify, 'AVB verify')
    (OUT / 'avb-info.txt').write_text(avb_info)
    (OUT / 'avb-verify.txt').write_text(avb_verify)
    boot_info = tool('unpack_bootimg', '--boot_img', image_path, '--out', work / 'unpack')
    (OUT / 'boot-info.txt').write_text(boot_info)
    require(struct.unpack_from('<I', final, 8)[0] == 0, 'kernel in control image')

    info = {
        'name': 'PLQ110-AERA-Test2-zstd',
        'base': 'AERA Test 2 content, ZSTD recompression only',
        'test2_sha256': info2['image_sha256'],
        'image_sha256': sha(final),
        'image_size': len(final),
        'unsigned_size': len(unsigned),
        'ramdisk_size': len(zstd_data),
        'ramdisk_expanded_size': len(cpio),
        'entry_count': len(entries),
        'avb_algorithm': 'NONE',
        'avb_rollback_index': rollback_index,
        'avb_max_payload': avb_max,
        'kernel_in_recovery': False,
        'hardware_tested': False,
        'difference_from_test2': 'Only LZ4 -> ZSTD ramdisk compression; CPIO content and executable bytes unchanged.',
        'network': 'Test 2 network behavior is intentionally unchanged (WiFi still loads peach module).',
    }
    (OUT / 'port.json').write_text(json.dumps(info, indent=2, ensure_ascii=False) + '\n')
    (OUT / 'SHA256SUMS').write_text(info['image_sha256'] + '  recovery.img\n')
    if work.exists():
        shutil.rmtree(work)
    print('ok', OUT, 'sha', info['image_sha256'], 'ramdisk', len(zstd_data),
          'entries', len(entries))


if __name__ == '__main__':
    main()
