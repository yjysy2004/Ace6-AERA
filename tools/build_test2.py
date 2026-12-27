#!/usr/bin/env python3
"""Build the unofficial PLQ110 AERA Test 2 recovery from the official 1cabc nightly."""
from pathlib import Path
import sys, os, re, json, stat, shutil, struct, uuid, hashlib
import subprocess as sp
HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE / '阶段04'))
from build_test1 import parse, pack, sec, texts, fixed, roundtrip
from inspect_ktm import require, sha, ramdisk, files

NIGHTLY = HERE / 'nightly-recovery.img'
NIGHTLY_SHA = '9065608d31fc1ab08ef3e9a1060762c1fe08b3c3db577f9e00119f486fb970df'
STOCK = Path('/storage/emulated/0/镜像/recovery.img')
STOCK_SHA = '43933d96cda42b247b3457b16c30b5af34996c13d7a8c2f04d2ab8c3dcfe660d'
TEST1 = BASE / '阶段04/交付/recovery.img'
TEST1_SHA = '4b60b892e586220f1e9cf654c191c2a8fe6f24304f1d37c1726a2234c68ac8ab'
MAIN = 'system/bin/recovery'
AUDIO = 'system/bin/aera-audio-service'
KSUD = 'sbin/ksud'
ROOT = 'recovery/root/'
FINA_LKM = HERE / 'finasu-aarch64_android15-6.6_kernelsu.ko'
FINA_KSUD = HERE / 'finasu-ksud-2.2.0'
FINA_APK = HERE / 'FinaSU_v2.2.0_33457-release.apk'
FINASU_LKM_SHA = '700fc044f185ea8dffa86f88ab1f336c8aa3051b15737fe44f8e6d90163ecdb7'
FINA_KSUD_SHA = '9917c1fc392abd0603ed595d2ce7725d8ac57af549f2dcbad72d99884268fc7f'
FINA_APK_SHA = '1c0803f9137e9317e81002742451ed4e07523c78932f1e4739b9711160e32bf3'
# The AOSP 16 mkbootimg and avbtool are the same pinned copies used for Test 1.
AOSP = BASE / '阶段04/aosp'
TOOLS = {
    'mkbootimg.py': '37d84b3d162e0bc62e36c1f4e1c63c85ea0caa9f29be023eb2f8efe006ad948c',
    'unpack_bootimg.py': 'a9d260978a63bd06a24b6347e7dee8a28ff96639793caea15dff6aa491316308',
    'avbtool.py': 'e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b',
}

def cstr(b, old, new, label=''):
    """Replace one NUL-delimited string in .rodata without changing code layout."""
    require(len(new) <= len(old), 'replacement too long: ' + repr(old))
    out = bytearray(b)
    base, n, flags = sec(b)['.rodata']
    r = bytes(b[base:base+n])
    needle = b'\0' + old + b'\0'
    require(r.count(needle) == 1, 'string count ' + repr(old) + ' in .rodata: ' + str(r.count(needle)))
    pos = base + r.find(needle) + 1
    out[pos:pos+len(old)] = new + b'\0' * (len(old) - len(new))
    return bytes(out), pos

def put(e, ino, k, v, mode=None):
    if k in e:
        h = list(e[k][0]); require(stat.S_ISREG(h[1]), 'not a regular file: ' + k)
    else:
        parent = str(Path(k).parent)
        if parent and parent != '.':
            current = ''
            for part in Path(parent).parts:
                current = str(Path(current) / part)
                if current not in e:
                    hd = [ino, 0o40755, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(current) + 1, 0]
                    e[current] = (hd, b''); ino += 1
                require(stat.S_ISDIR(e[current][0][1]), 'not a directory: ' + current)
        h = [ino, 0o100644, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0]
        ino += 1
    if mode is not None:
        require(stat.S_IMODE(mode) in (0o644, 0o755, 0o640, 0o750, 0o700, 0o600), 'mode ' + oct(mode))
        h[1] = stat.S_IFREG | mode
    h[6] = len(v); h[11] = len(k.encode()) + 1
    e[k] = (h, v)
    return ino

def padstr(s, n):
    b = s.encode()
    return b + b'\0' * (n - len(b))

def build():
    require(NIGHTLY.exists() and sha(NIGHTLY.read_bytes()) == NIGHTLY_SHA, 'nightly changed')
    require(STOCK.exists() and sha(STOCK.read_bytes()) == STOCK_SHA, 'stock changed')
    require(TEST1.exists() and sha(TEST1.read_bytes()) == TEST1_SHA, 'Test1 changed')
    require(sha(FINA_LKM.read_bytes()) == FINASU_LKM_SHA, 'FinaSU LKM changed')
    require(sha(FINA_KSUD.read_bytes()) == FINA_KSUD_SHA, 'FinaSU ksud changed')
    require(sha(FINA_APK.read_bytes()) == FINA_APK_SHA, 'FinaSU APK changed')
    for name, h in TOOLS.items(): require(sha((AOSP/name).read_bytes()) == h, name)
    base_img = NIGHTLY.read_bytes()
    stock = STOCK.read_bytes()
    test1 = TEST1.read_bytes()
    old = parse(ramdisk(base_img))
    e = dict(old)
    ino = max(h[0] for h, _ in e.values()) + 1
    info = {'name':'PLQ110-AERA-Test2', 'base': 'official AERA nightly 1cabc509', 'nightly_sha256': NIGHTLY_SHA,
            'stock_sha256': STOCK_SHA, 'test1_sha256': TEST1_SHA, 'fina_lkm_sha256': FINASU_LKM_SHA,
            'fina_ksud_sha256': FINA_KSUD_SHA, 'fina_apk_sha256': FINA_APK_SHA,
            'hardware_tested': False, 'fina_provider': 'kernelsu-next slot', 'kept_providers':['KernelSU','SukiSU Ultra']}
    removed = []
    def drop(k):
        if k in e:
            removed.append(k); del e[k]
    # Restore the exact target hardware and touch assets from stage 03.
    overlay = BASE / '阶段03/draft03/overlay'
    hardware = BASE / '阶段03/draft03/ktm-hardware.sha256'
    for line in hardware.read_text().splitlines():
        h, k = line.split('  ', 1)
        p = overlay / k
        require(p.exists() and sha(p.read_bytes()) == h, 'hardware source ' + k)
        mode = 0o755 if '/vendor/bin/' in k or '/system/bin/' in k or '/sbin/' in k else 0o644
        key = k[len(ROOT):] if k.startswith(ROOT) else k
        ino = put(e, ino, key, p.read_bytes(), mode)
    # Target-specific security components verified in Test 1; the nightly base
    # keeps dodge's NXP binaries unless these are replaced or removed.
    t1 = parse(ramdisk(test1))
    for k in ['vendor/bin/hw/android.hardware.boot-service.qti',
              'vendor/bin/hw/android.hardware.security.keymint-service-qti',
              'vendor/bin/hw/vendor.oplus.hardware.biometrics.fingerprint@2.1-service_uff',
              'vendor/lib64/libqtikeymint.so',
              'vendor/lib64/vendor.oplus.hardware.commondcs-V1-ndk.so']:
        require(k in t1, 'missing Test1 target component ' + k)
        mode = 0o755 if '/bin/' in k else 0o644
        ino = put(e, ino, k, t1[k][1], mode)
    # Device tree init scripts.  QCOM keeps audio enabled and has no NXP start.
    wroot = HERE / 'work2/recovery/root'
    for k in ['init.recovery.qcom.rc', 'init.recovery.fingerprint.rc', 'init.recovery.ktm-touch.rc',
              'vendor/bin/prepdecrypt.sh', 'system/bin/aera-audio-bootstrap']:
        ino = put(e, ino, k, (wroot/k).read_bytes(), 0o750 if k.startswith('init.recovery.') else 0o755)
    # Remove donor-only NXP security components and the donor project static NV.
    for k in ['vendor/odm/bin/hw/android.hardware.security.keymint-service.strongbox-nxp',
              'vendor/odm/bin/hw/android.hardware.weaver-service.nxp',
              'vendor/odm/etc/init/android.hardware.security.keymint3-service.strongbox.nxp.qcom.rc',
              'vendor/odm/etc/init/android.hardware.weaver-service.nxp.rc',
              'vendor/odm/etc/vintf/manifest/android.hardware.security.keymint3-service.strongbox.nxp.xml',
              'vendor/odm/etc/vintf/manifest/android.hardware.weaver-service.nxp.xml',
              'vendor/odm/etc/vintf/manifest/manifest_oplus_keymint_aidl.xml',
              'vendor/odm/etc/vintf/manifest/manifest_oplus_weaver_aidl.xml',
              'vendor/odm/etc/vintf/manifest/secure_element-service.xml',
              'vendor/odm/lib64/ese_weaver.nxp.so',
              'vendor/odm/lib64/libjc_keymint3.nxp.so',
              'vendor/odm/lib64/libjc_keymint_transport.nxp.so',
              'vendor/odm/lib64/vendor.oplus.hardware.weaver-V1-ndk.so',
              'system/etc/aera/mobile/23821/oplusstanvbk.img']:
        drop(k)
    # Target properties from the actual installed system/vendor, not a fake version.
    p = e['prop.default'][1]
    p = p.replace(b'dodge', b'ktm').replace(b'OnePlus 13', b'OnePlus Ace 6').replace(b'1749744156655', b'1796446010005')
    p += b'\nro.ktm.port=UNOFFICIAL-Test2\nro.ktm.product=PLQ110\n'
    oldid = b'7db8f932-2d10-4898-a939-a55187b9718a'
    newid = str(uuid.uuid5(uuid.NAMESPACE_DNS, 'test2.ktm.PLQ110.aera.local')).encode()
    p = p.replace(oldid, newid)
    sysprop = Path('/system/build.prop').read_text(errors='strict').splitlines()
    def pv(lines, key):
        vals = [x.split('=', 1)[1] for x in lines if x.startswith(key + '=')]
        require(len(vals) == 1, 'target property ' + key + ' count ' + str(len(vals)))
        return vals[0].encode()
    rel = pv(sysprop, 'ro.build.version.release'); patch = pv(sysprop, 'ro.build.version.security_patch')
    ven = lambda key: pv(Path('/vendor/build.prop').read_text(errors='strict').splitlines(), key)
    p = p.replace(b'ro.build.version.release=99.87.36\n', b'ro.build.version.release=' + rel + b'\n')
    p = p.replace(b'ro.build.version.release_or_codename=99.87.36\n', b'ro.build.version.release_or_codename=' + rel + b'\n')
    p = p.replace(b'99.87.36', b'16').replace(b'2099-12-31', patch)
    p = p.replace(b'ro.board.platform=sm8750\n', b'ro.board.platform=' + ven('ro.board.platform') + b'\n')
    p = p.replace(b'ro.product.board=\n', b'ro.product.board=' + ven('ro.product.board') + b'\n')
    require(b'ro.product.board=' + ven('ro.product.board') + b'\n' in p, 'board property')
    p = p.replace(b'ro.product.first_api_level=34\n', b'ro.product.first_api_level=' + ven('ro.product.first_api_level') + b'\n')
    p = p.replace(b'ro.board.first_api_level=34\n', b'ro.board.first_api_level=' + ven('ro.board.first_api_level') + b'\n')
    p = p.replace(b'ro.board.api_level=202504\n', b'ro.board.api_level=' + ven('ro.board.api_level') + b'\n')
    require(b'dodge' not in p and b'OnePlus 13' not in p and b'2099-12-31' not in p and b'99.87.36' not in p, 'stale target property')
    ino = put(e, ino, 'prop.default', p)
    c = e['system/etc/aera.cfg'][1].replace(oldid, newid)
    require(newid in c, 'aera id')
    ino = put(e, ino, 'system/etc/aera.cfg', c)
    decrypt = e['vendor/bin/prepdecrypt.sh'][1]
    require(b'osver_twrp="17"' in decrypt and b'patchlevel_twrp="2026-12-01"' in decrypt, 'target decrypt defaults')
    # The audio service binary must accept the target init argument and log target names.
    a = e[AUDIO][1]
    a, _ = cstr(a, b'--dodge-stock-agm', b'--stock-agm', 'audio mode')
    for old_s, new_s in [(b'Dodge stock AGM', b'Ace 6 stock AGM'),
                         (b'Dodge stock PAL', b'Ace 6 stock PAL'),
                         (b'Refusing to start without the Dodge stock AGM mode.',
                          b'Refusing to start without the Ace 6 stock AGM mode.'),
                         (b'Dodge stock AGM/PAL audio services are ready.',
                          b'Ace 6 stock AGM/PAL audio services are ready.')]:
        a, _ = cstr(a, old_s, new_s, 'audio label')
    ino = put(e, ino, AUDIO, bytes(a), 0o755)
    # Main program: keep the upgraded 1cabc executable untouched, change only metadata and
    # the root-manager provider strings (see disassembly check for the 14->7 byte compare).
    m = e[MAIN][1]
    m, info['literal_edits'] = fixed(m)
    for old_s, new_s in [(b'KernelSU Next', b'FinaSU'),
                         (b'KernelSU-Next/KernelSU-Next', b'LyraVoid/FinaSU'),
                         (b'com.rifsxd.ksunext', b'me.yuki.fina'),
                         (b'kernelsu_next_', b'finasu_')]:
        m, off_s = cstr(m, old_s, new_s)
        info.setdefault('root_edits', []).append({'old':old_s.decode(), 'new':new_s.decode(), 'offset':off_s})
    # ManagerAssetName: provider 2 must compare "finasu_" (7 bytes), not "kernelsu_next_" (14).
    off = 0x981164
    mb = bytearray(m)
    require(mb[off:off+4] == bytes.fromhex('c2018052'), 'unexpected manager filter instruction')
    mb[off:off+4] = bytes.fromhex('e2008052')
    m = bytes(mb)
    original_main = e[MAIN][1]
    for section_name, (section_off, section_size, section_flags) in sec(original_main).items():
        if not (section_flags & 4) or not section_size:
            continue
        before = original_main[section_off:section_off+section_size]
        after = m[section_off:section_off+section_size]
        if section_name == '.text':
            expected = bytearray(before)
            expected[off-section_off:off-section_off+4] = bytes.fromhex('e2008052')
            require(after == expected, 'Unexpected executable modification in .text')
        else:
            require(after == before, 'Unexpected executable section modification: ' + section_name)
    ino = put(e, ino, MAIN, bytes(m), 0o755)
    # Align the shipped ksud selection with the three selected providers.
    # AERA root manager still gets its original ksud; the FinaSU ksud is used for
    # FinaSU boot-patch arguments and for module operations when FinaSU markers exist.
    aera_ksud = e[KSUD][1]
    wrapper = b'''#!/system/bin/sh
PATH=/system/bin:/sbin
if [ "$1" = "module" ]; then
  decision=
  slot="$(getprop ro.boot.slot_suffix)"
  receipt="/sdcard/AERA/RootManager/receipts/init_boot_${slot#_}.json"
  if [ -r "$receipt" ]; then
    if grep -qE '"provider"[[:space:]]*:[[:space:]]*"FinaSU"' "$receipt"; then
      decision=fina
    elif grep -qE '"provider"[[:space:]]*:[[:space:]]*"(KernelSU|SukiSU Ultra)"' "$receipt"; then
      decision=aera
    fi
  fi
  if [ -z "$decision" ]; then
    if [ -x /data/adb/ksud ] && [ -d /data/adb/ksu ]; then
      if [ -d /data/adb/ksu/sui ] || [ -d /data/adb/ksu/finasu-susfs ] || [ -d /data/adb/modules/finasu-sui ]; then
        decision=fina
      else
        decision=aera
      fi
    else
      decision=aera
    fi
  fi
  if [ "$decision" = "fina" ]; then exec /sbin/ksud-fina "$@"; fi
  exec /sbin/ksud-aera "$@"
fi
if [ "$1" = "boot-patch" ]; then
  for arg in "$@"; do
    case "$arg" in
      */aarch64_*_kernelsu.ko|*/kernelsu-next/*) exec /sbin/ksud-fina "$@";;
    esac
  done
  exec /sbin/ksud-aera "$@"
fi
exec /sbin/ksud-aera "$@"
'''
    ino = put(e, ino, 'sbin/ksud-aera', aera_ksud, 0o755)
    ino = put(e, ino, 'sbin/ksud-fina', FINA_KSUD.read_bytes(), 0o755)
    ino = put(e, ino, KSUD, wrapper, 0o755)
    # Replace kernelSU Next with FinaSU in the provider catalog and bundled LKM.
    catalog_key = 'system/etc/aera/root-providers/providers.json'
    cat = json.loads(e[catalog_key][1])
    found = 0
    for prov in cat['providers']:
        if prov.get('id') == 'kernelsu-next':
            prov['name'] = 'FinaSU'; prov['repository'] = 'LyraVoid/FinaSU'; prov['version'] = 'v2.2.0'
            prov['assets'] = [{'kmi':'android15-6.6', 'name':'aarch64_android15-6.6_kernelsu.ko',
                               'size':len(FINA_LKM.read_bytes()), 'sha256':FINASU_LKM_SHA, 'archive':False}]
            found += 1
    require(found == 1, 'provider catalog 2')
    cat['generated'] = '2026-12-27'
    ino = put(e, ino, catalog_key, (json.dumps(cat, indent=2) + '\n').encode())
    ino = put(e, ino, 'system/etc/aera/root-providers/kernelsu-next/aarch64_android15-6.6_kernelsu.ko',
              FINA_LKM.read_bytes(), 0o644)
    # License/notice in the already-open recovery filesystem.
    ino = put(e, ino, 'system/etc/aera/finasu/LICENSE', (HERE/'license-finasu.txt').read_bytes(), 0o644)
    ino = put(e, ino, 'system/etc/aera/finasu/NOTICE.txt',
              (b'FinaSU v2.2.0 (uapi 7) / LyraVoid/FinaSU\n'
               b'Official release: https://github.com/LyraVoid/FinaSU/releases/tag/v2.2.0\n'
               b'Source reference: 708bf72d7864dbcb3c20ff79f09b756e5ce587eb\n'
               b'Embedded ksud/LKM extracted from the official release assets; GPL-3.0 text in LICENSE.\n'
               b'This unofficial recovery bundles the binary for local testing only.\n'), 0o644)
    ino = put(e, ino, 'system/etc/ktm-port.txt',
              (b'PLQ110 / OnePlus Ace 6 / ktm: unofficial binary port Test 2.\n'
               b'Mainline AERA core 1cabc509 built by the official nightly on 2026-11-15.\n'
               b'Hardware: SM8750 / sun, target GPU, touch, audio and cellular assets.\n'
               b'Root manager: KernelSU, FinaSU 2.2.0 (replacing KernelSU Next), SukiSU Ultra.\n'
               b'FinaSU manager package: me.yuki.fina. Not an official Ace 6 release.\n'), 0o644)
    # Refresh embedded inventories after all edits.
    files_list = '.\n' + '\n'.join(sorted(e)) + '\n'
    ino = put(e, ino, 'ramdisk-files.txt', files_list.encode())
    manifest = b''.join((sha(e[k][1]) + '  ./' + k + '\n').encode() for k in sorted(e)
                        if k != 'ramdisk-files.sha256sum' and stat.S_ISREG(e[k][0][1]))
    ino = put(e, ino, 'ramdisk-files.sha256sum', manifest)
    info['removed'] = sorted(set(old) - set(e)); info['added'] = sorted(set(e) - set(old))
    info['modified'] = sorted(k for k in set(old) & set(e) if old[k] != e[k])
    info['entry_count'] = len(e)
    a = pack(e)
    require(parse(a) == e, 'CPIO roundtrip')
    compressed = roundtrip(a, 12)
    require(len(compressed) + 4096 + 69632 < len(stock), 'ramdisk exceeds safe estimate')
    out = HERE / 'Test2'; out.mkdir(exist_ok=False)
    work = out / 'work'; work.mkdir()
    os.environ.update({'TMPDIR': str(work), 'PYTHONDONTWRITEBYTECODE': '1', 'LC_ALL': 'C'})
    def tool(name, *args):
        return sp.check_output([sys.executable, '-B', str(AOSP/(name+'.py')), *map(str, args)], cwd=work, stderr=sp.STDOUT).decode()
    ram = work / 'ramdisk.lz4'; ram.open('xb').write(compressed)
    img = out / 'recovery.img'
    osver = struct.unpack_from('<I', stock, 16)[0]
    major, minor, patch = osver >> 25, (osver >> 18) & 127, (osver >> 11) & 127
    year, month = ((osver >> 4) & 127) + 2000, osver & 15
    tool('mkbootimg','--header_version','4','--pagesize','4096','--os_version',f'{major}.{minor}.{patch}',
         '--os_patch_level',f'{year:04d}-{month:02d}-01','--ramdisk',ram,'--output',img)
    unsigned = img.read_bytes()
    require(unsigned[:12] == stock[:12] and unsigned[16:4096] == stock[16:4096] and unsigned[4096:4096+len(compressed)] == compressed, 'header check')
    rb = struct.unpack_from('>Q', stock, struct.unpack_from('>Q', stock, len(stock)-44)[0]+112)[0]
    tool('avbtool','add_hash_footer','--image',img,'--partition_name','recovery','--partition_size',len(stock),
         '--hash_algorithm','sha256','--algorithm','NONE','--rollback_index',rb,'--salt',sha(unsigned)[:32],
         '--prop','com.android.build.recovery.fingerprint:aera/ktm/ktm:16/BP2A.250605.031.A2/Test2:eng/test-keys')
    final = img.read_bytes()
    require(len(final) == len(stock) and final[-64:-60] == b'AVBf' and ramdisk(final) == a and parse(ramdisk(final)) == e, 'output check')
    avb = tool('avbtool','info_image','--image',img); (out/'avb-info.txt').open('x').write(avb)
    verify = tool('avbtool','verify_image','--image',img); (out/'avb-verify.txt').open('x').write(verify)
    require(re.search(r'Algorithm:\s+NONE', avb), 'AVB not NONE')
    unpack = work / 'unpacked'
    boot_info = tool('unpack_bootimg', '--boot_img', img, '--out', unpack)
    (out/'boot-info.txt').open('x').write(boot_info)
    require((unpack/'ramdisk').read_bytes() == compressed, 'independent ramdisk unpack mismatch')
    info.update({'image_size':len(final), 'image_sha256':sha(final), 'ramdisk_size':len(compressed),
                 'unsigned_size':len(unsigned), 'avb_max_payload':int(tool('avbtool','add_hash_footer','--partition_size',len(stock),'--calc_max_image_size')),
                 'avb_rollback_index':rb, 'avb_flags':0})
    (out/'port.json').open('x').write(json.dumps(info, indent=2, ensure_ascii=False)+'\n')
    (out/'SHA256SUMS').open('x').write(sha(final)+'  recovery.img\n')
    print('ok', out/'recovery.img', len(compressed), sha(final), 'entries', len(e))
if __name__ == '__main__':
    build()
