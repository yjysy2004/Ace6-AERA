import ctypes as c, ctypes.util, hashlib, stat, struct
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
def parse(a):
    # Keep inode, permissions, ownership, devices and symlink payloads; no extraction.
    result={};pos=0
    while pos+110<=len(a):
        require(a[pos:pos+6]==b'070701','newc header')
        h=[int(a[pos+i:pos+i+8],16) for i in range(6,110,8)];pos+=110
        require(1<=h[11]<=4096 and a[pos+h[11]-1]==0,'name size')
        k=a[pos:pos+h[11]-1].decode();pos=(pos+h[11]+3)&~3
        require(k not in result and not k.startswith('/') and '..' not in k.split('/') and '\0' not in k and pos+h[6]<=len(a),'bad path or length '+k)
        v=bytes(a[pos:pos+h[6]]);pos=(pos+h[6]+3)&~3
        if k=='TRAILER!!!':
            require(not any(a[pos:]),'trailer');return result
        require(h[4]==1 and stat.S_IFMT(h[1]) in [stat.S_IFDIR,stat.S_IFREG,stat.S_IFLNK],'unsupported file type '+k)
        result[k]=(h,v)
    raise ValueError('no trailer')
def pack(entries):
    a=bytearray()
    for k,(h,v) in list(sorted(entries.items()))+[('TRAILER!!!',([0,0o755,0,0,1,0,0,0,0,0,0,11,0],b''))]:
        h=h.copy();h[6]=len(v);h[11]=len(k.encode())+1
        a.extend(('070701'+''.join('%08x'%x for x in h)+k+'\0').encode());a.extend(b'\0'*(-len(a)%4));a.extend(v);a.extend(b'\0'*(-len(a)%4))
    a.extend(b'\0'*(-len(a)%512));return a
def roundtrip(a,level):
    f=c.CDLL(ctypes.util.find_library('lz4') or 'liblz4.so.1').LZ4_compress_HC
    f.argtypes=[c.c_void_p,c.c_void_p,c.c_int,c.c_int,c.c_int];buf=c.create_string_buffer(8500000);result=bytearray(b'\x02\x21\x4c\x18')
    for pos in range(0,len(a),8388608):
        n=min(8388608,len(a)-pos);z=f(c.byref(c.c_char.from_buffer(a,pos)),buf,n,len(buf),level);require(z>0,'compression failure');result+=struct.pack('<I',z)+buf.raw[:z]
    return result
