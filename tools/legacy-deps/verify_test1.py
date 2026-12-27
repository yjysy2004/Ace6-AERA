#!/usr/bin/env python3
"""Offline independent validation. No boot or ADB calls."""
from build_test1 import *
import ctypes as C,ctypes.util,xml.etree.ElementTree as ET

def other_cpio(a):
    lib=C.CDLL(ctypes.util.find_library('archive'));P=C.c_void_p;I=C.c_int
    def api(k,r,*t):
        f=getattr(lib,'archive_'+k);f.restype=r;f.argtypes=t;return f
    ar=api('read_new',P)();require(ar and api('read_support_format_cpio',I,P)(ar)==0,'archive format')
    buf=(C.c_ubyte*len(a)).from_buffer(a);require(api('read_open_memory',I,P,P,C.c_size_t)(ar,buf,len(a))==0,'open cpio')
    next_header=api('read_next_header',I,P,C.POINTER(P));name=api('entry_pathname',C.c_char_p,P);mode=api('entry_mode',C.c_uint,P);uid=api('entry_uid',C.c_int64,P);gid=api('entry_gid',C.c_int64,P);link=api('entry_symlink',C.c_char_p,P);read=api('read_data',C.c_ssize_t,P,P,C.c_size_t)
    tmp=C.create_string_buffer(256*1024);items={};meta={};entry=P()
    try:
        while True:
            result=next_header(ar,C.byref(entry))
            if result==1:break
            require(result==0,'archive read error');k=name(entry).decode();require(k not in items and '..' not in k.split('/') and not k.startswith('/'),'duplicate/path escape')
            m=mode(entry);meta[k]=[m,uid(entry),gid(entry)];data=bytearray()
            if stat.S_ISLNK(m):data=link(entry)
            elif stat.S_ISREG(m):
                while True:
                    got=read(ar,tmp,len(tmp));require(got>=0,'payload read error')
                    if not got:break
                    data.extend(tmp.raw[:got])
            items[k]=bytes(data)
    finally:api('read_free',I,P)(ar)
    return items,meta

def verify(out):
    info=json.loads((out/'port.json').read_bytes());b=(out/OUTNAME).read_bytes();require(sha(b)==info['image_sha256'] and len(b)==100*1024**2,'image identity')
    require(b[-64:-60]==b'AVBf' and b[8:12]==b'\0'*4 and b[40:44]==b'\4\0\0\0','boot type')
    orig,off,sz=struct.unpack_from('>3Q',b,len(b)-52);v=b[off:off+sz];auth,auxsz,algo=struct.unpack_from('>QQI',v,12);require(v[:4]==b'AVB0' and auth==algo==0 and off==orig and struct.unpack_from('>I',v,120)[0]==0,'AVB header')
    p=256+auth+struct.unpack_from('>Q',v,96)[0];end=p+struct.unpack_from('>Q',v,104)[0];valid=0
    while p<end:
        typ,n=struct.unpack_from('>QQ',v,p)
        if typ==2:
            length,alg,np,ns,nd,flag=struct.unpack_from('>Q32sIIII',v,p+16);t=v[p+132:p+132+np+ns+nd];require(t[:np]==b'recovery' and length==orig and alg.rstrip(b'\0')==b'sha256' and flag==0 and hashlib.sha256(t[np:np+ns]+b[:length]).digest()==t[np+ns:],'AVB digest');valid+=1
        p+=n+16
    require(valid==1 and p==end and sz==256+auth+auxsz,'descriptor count')
    d,m=other_cpio(ramdisk(b));require(len(d)==info['entry_count'],'entry count');require(d['init']==b'/system/bin/init' and d['etc']==b'/system/etc','init layout')
    with zipfile.ZipFile(prev.DONOR) as z:old,mo=other_cpio(ramdisk(z.read('recovery.img')))
    require(texts(old[MAIN])==texts(d[MAIN]),'core code drift');require(set(old)-set(d)==set(info['removed']) and set(d)-set(old)==set(info['added']),'manifest changes')
    perms=[k for k in mo.keys()&m.keys() if m[k]!=mo[k]];require(not perms,'permissions changed '+str(perms));require(not [k for k in m if stat.S_ISLNK(m[k][0]) and d[k]!=old[k]],'link drift')
    manifest=dict((s.split('  ./',1)[1],s.split('  ./',1)[0]) for s in d[META[1]].decode().splitlines());require(set(manifest)=={k for k in d if stat.S_ISREG(m[k][0]) and k!=META[1]},'manifest entries');require(all(sha(d[k])==digest for k,digest in manifest.items()),'manifest mismatch')
    require(all(sha(d[k])==x for k,x in info['stage03'].items()),'hardware overlay changed');require(not [k for k in d if '23821' in k or 'oplusstanvbk' in k or 'aera-cellular-provider' in k],'donor cellular data');require(not re.search(rb'dodge|OnePlus 13|PJZ110',d['prop.default']),'donor model');require(d[FLAGS]==old[FLAGS] and d[FSTAB]==old[FSTAB],'fstab drift')
    services=[];unresolved={};globals_match={};newlib={};total=0
    for k,v in d.items():
        if k.endswith('.rc'):
            for command in re.findall(rb'(?m)^service [^ \n]+ (/[^ \t\r\n]+)',v):
                name=command[1:].decode()
                if name.startswith(('vendor/','odm/','system/bin/aera','system/bin/recovery')):
                    require(name in d and m[name][0]&0o111,'service executable '+name);services.append(name)
    for k in list(info['hal'])+['vendor/bin/ktm-touchDaemon','vendor/bin/hw/vendor-oplus-hardware-touch-V2-hbp5-service']:
        v=d[k];deps,imports,_=symbols(v);total+=len(imports);exports=set();miss=[]
        search=['vendor/lib64/','system/lib64/','vendor/odm/lib64/']
        if 'touch' in k:search.insert(0,'vendor/lib64/ktm-touch/')
        for dep in deps:
            chosen=next((prefix+dep for prefix in search if prefix+dep in d),None) if not dep.startswith('/') else dep[1:]
            if not chosen or chosen not in d:miss.append(dep);continue
            exports.update(symbols(d[chosen])[2])
        if miss or imports-exports:unresolved[k]={'libraries':miss,'symbols':sorted(imports-exports)}
        newlib[k]={'imports':len(imports),'libraries':len(deps)}
    report={'bytes':len(b),'sha256':sha(b),'independent_libarchive_entries':len(d),'hashes_verified':len(manifest),'symlinks_verified':sum(stat.S_ISLNK(x[0]) for x in m.values()),'hardware_files_verified':len(info['stage03']),'unchanged_features':{k:d[k]==old[k] for k in ['sbin/ksud','system/bin/adbd','system/bin/aera-netfs','system/bin/mke2fs','system/bin/aera-browser-jail','system/bin/aera-fingerprint','system/bin/aera-otaripper','system/bin/fastbootd','system/bin/update_engine_sideload','sbin/magiskboot'] if k in d},'checked_init_commands':len(services),'AVB_hash_descriptor_matches':True,'OEM_signature':False,'new_service_imports':total,'services':newlib,'unresolved':unresolved,'main_code_unchanged':True,'hardware_tested':False}
    print(json.dumps(report,indent=1)[:3600]);return report
if __name__=='__main__':
    out=HERE/sys.argv[1];report=verify(out);require(not report['unresolved'],'unresolved binary dependencies');(out/'independent.json').open('x').write(json.dumps(report,indent=2)+'\n')
