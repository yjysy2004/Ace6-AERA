#!/usr/bin/env python3
"""Read-only inventory for PLQ110 stock and AERA dodge ramdisks. Python 3 + liblz4."""
import ctypes as c, ctypes.util, hashlib, json, re, struct, sys, zipfile
from pathlib import Path

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def ramdisk(b):
    require(len(b) == 104857600 and b[:8] == b'ANDROID!', 'not a 100 MiB Android image')
    k, size, _, hdr = struct.unpack_from('<4I', b, 8)
    require(not k and hdr == 1584 and struct.unpack_from('<I',b,40)[0] == 4, 'unexpected header')
    require(b[4096:4100] == b'\x02\x21\x4c\x18' and 4 < size <= len(b)-4096, 'not legacy LZ4')
    decode = c.CDLL(ctypes.util.find_library('lz4') or 'liblz4.so.1').LZ4_decompress_safe
    decode.argtypes = (c.c_char_p, c.c_void_p, c.c_int, c.c_int)
    block = c.create_string_buffer(8*1024**2)
    out = bytearray(); pos = 4100; end = 4096+size
    while pos < end:
        n = struct.unpack_from('<I',b,pos)[0]; pos += 4
        require(n and pos+n <= end, 'invalid LZ4 block')
        m = decode(b[pos:pos+n],block,n,len(block)); pos += n
        require(m>0 and len(out)+m <= 512*1024**2, 'bad or oversized ramdisk')
        out.extend(block.raw[:m])
    return out

def files(b):
    a = ramdisk(b); pos = 0; items = {}
    while pos < len(a):
        require(a[pos:pos+6] in (b'070701',b'070702'), 'unexpected newc header')
        hdr = [int(a[pos+k:pos+k+8],16) for k in range(6,110,8)]
        start = pos+110; end = start+hdr[11]
        require(start < end <= len(a) and a[end-1]==0, 'bad name')
        name = a[start:end-1].decode(); pos = (end+3)&~3
        if name == 'TRAILER!!!':
            require(not any(a[pos:]), 'unexpected trailing archive')
            return items
        require(pos+hdr[6] <= len(a), 'bad entry length')
        if hdr[1]&0o170000 == 0o100000:
            require(name not in items, 'duplicate regular file')
            items[name]=bytes(a[pos:pos+hdr[6]])
        pos=(pos+hdr[6]+3)&~3
    raise ValueError('cpio trailer not found')

def load(source, donor=False):
    if donor:
        with zipfile.ZipFile(source) as z:
            require(z.getinfo('recovery.img').file_size==104857600, 'unexpected zip entry size')
            b=z.read('recovery.img')
    else:
        b=Path(source).read_bytes()
    metadata={'image_sha256':sha(b),'ramdisk_bytes':struct.unpack_from('<I',b,12)[0], 'avb_footer':b[-64:-60]==b'AVBf'}
    data=files(b)
    metadata['regular_files']=len(data)
    metadata['ko']={k:re.findall(rb'vermagic=([^\x00]+)',v)[0].decode(errors='replace') if b'vermagic=' in v else None for k,v in data.items() if k.endswith('.ko')}
    metadata['hw_files']=[k for k in data if re.search('hbp|touch|weaver|keymint|strongbox|gatekeeper|kgsl|modules.load|ksud$|fstab',k,re.I)]
    metadata['hw_rc']={k:[s.strip()[:400] for s in v.decode(errors='replace').splitlines() if re.search('hbp|touch[Dd]aemon|oplus.*touch|s3910|kgsl|weaver',s,re.I)] for k,v in data.items() if k.endswith(('.rc','.sh','modules.load')) and re.search(rb'hbp|touch[Dd]aemon|oplus.*touch|s3910|kgsl|weaver',v,re.I)}
    return metadata,data

if __name__=='__main__':
    if len(sys.argv)!=3: sys.exit('Usage: python3 inspect_ktm.py stock.img AERA-dodge.zip')
    print(json.dumps({'stock':load(sys.argv[1])[0], 'donor':load(sys.argv[2],True)[0]},indent=2,ensure_ascii=False))
