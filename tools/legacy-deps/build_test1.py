#!/usr/bin/env python3
"""Offline PLQ110 bring-up. Run with python3 -B build_test1.py NEW_NAME. No device writes."""
from pathlib import Path
import os,sys,subprocess as sp,re,struct,hashlib,json,zipfile,stat,uuid
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'阶段03'))
from prepare03 import prev,fetch,SOURCE,VDIGEST,roundtrip,ROOT,symbols
from inspect_ktm import require,sha,ramdisk,files
D3=HERE.parent/'阶段03'/'draft03'
TREE=HERE.parent/'阶段03/review/device/oneplus/ktm/recovery/root'
STOCK=prev.IMG/'recovery.img'
OUTNAME='AERA-PLQ110-ktm-UNOFFICIAL-Test1-recovery.img'
MAIN='system/bin/recovery'
FLAGS='system/etc/twrp.flags'
FSTAB='system/etc/recovery.fstab'
META=['ramdisk-files.txt','ramdisk-files.sha256sum']
TOOLS={'avbtool.py':'e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b','mkbootimg.py':'37d84b3d162e0bc62e36c1f4e1c63c85ea0caa9f29be023eb2f8efe006ad948c','unpack_bootimg.py':'a9d260978a63bd06a24b6347e7dee8a28ff96639793caea15dff6aa491316308','gki/generate_gki_certificate.py':'1bb1feec68a13da18d581aa2c631798f86f6bc10b55d587b2dd31446a0f8a203'}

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

def sec(b):
    h=struct.unpack_from('<16sHHIQQQIHHHHHH',b,0);off=h[6];sz,num,ndx=h[-3:];tab=[struct.unpack_from('<IIQQQQIIQQ',b,off+sz*j) for j in range(num)];names=b[tab[ndx][4]:tab[ndx][4]+tab[ndx][5]]
    return {names[t[0]:].split(b'\0')[0].decode():(t[4],t[5],t[2]) for t in tab}

def texts(b):return {k:sha(b[p:p+n]) for k,(p,n,flags) in sec(b).items() if flags&4 and n}

def fixed(b):
    # Only device-specific string data in a known, read-only, non-executable section.
    base,n,flags=sec(b)['.rodata'];require(not flags&5,'unexpected rodata');edits=[];result=bytearray(b)
    cases=[(b'15354134528',b'17272143872'),(b'/sys/class/thermal/thermal_zone45/temp',b'/sys/class/thermal//thermal_zone1/temp'),(b'PJZ110,OP5D55L1,OP5D0DL1,CPH2649,CPH2653,CPH2655',b'PLQ110,ktm'),(b'Official',b'KTM-Test')]
    for old,new in cases:
        needle=b'\0'+old+b'\0';p=b.index(needle)+1
        require(b.count(needle)==1 and base<=p and p+len(old)<base+n and len(new)<=len(old),'rodata guard '+str(old))
        result[p:p+len(old)]=new.ljust(len(old),b'\0');edits.append({'offset':p,'original':old.decode(),'port':new.decode()})
    require(len(result)==len(b) and texts(result)==texts(b),'executable section drift');return bytes(result),edits

def replace_once(b,x,y):
    require(b.count(x)==1,'unexpected token '+repr(x));return b.replace(x,y)

def vendor_hal(k,compat,out,donor):
    b=fetch(k);result=b
    if compat:
        path=out/('local-'+Path(k).name);path.open('xb').write(b)
        sp.run(['patchelf','--replace-needed','libc++.so',compat,str(path)],check=True)
        result=path.read_bytes();require(texts(b)==texts(result) and symbols(result)[0]==symbols(donor)[0],'HAL runtime linkage mismatch')
    return result,{'original':sha(b),'output':sha(result),'runtime':compat or 'unaltered','executable_sections_unchanged':texts(b)==texts(result)}

def build(dest):
    require(re.fullmatch(r'[a-zA-Z0-9_-]+',dest),'new folder name required');out=HERE/dest;out.mkdir(exist_ok=False);work=out/'intermediate';work.mkdir();os.environ.update({'TMPDIR':str(work),'PYTHONDONTWRITEBYTECODE':'1','LC_ALL':'C'})
    for k,h in TOOLS.items():require(sha((HERE/'aosp'/k).read_bytes())==h,k)
    def tool(n,*args):return sp.check_output([sys.executable,'-B',str(HERE/'aosp'/(n+'.py')),*map(str,args)],cwd=work,stderr=sp.STDOUT).decode()
    with SOURCE.open('rb') as f:require(hashlib.file_digest(f,'sha256').hexdigest()==VDIGEST,'vendor')
    sp.run(['sha256sum','--quiet','-c','SHA256SUMS'],cwd=D3,check=True)
    stock=STOCK.read_bytes();require(sha(stock)=='43933d96cda42b247b3457b16c30b5af34996c13d7a8c2f04d2ab8c3dcfe660d','stock mismatch')
    with zipfile.ZipFile(prev.DONOR) as z:donor=z.read('recovery.img')
    require(sha(donor)=='b72a0358967684da9705e04752e6174ec4206019bf334e60f3ef987336b02858','donor mismatch');orig=parse(ramdisk(donor));e=dict(orig)
    info={'target':'PLQ110 / OnePlus Ace 6 / ktm / 24851','official':False,'base':'42ed6b66808200ce0d388bb0b4f05e4c2af4d207','stock_sha256':sha(stock),'donor_sha256':sha(donor),'vendor_sha256':VDIGEST,'aosp_tools':TOOLS,'host_only':True,'hardware_tested':False,'hal':{}}
    ino=max(h[0] for h,_ in e.values())+1
    def put(k,v,mode=None):
        nonlocal ino
        if k in e:
            h=e[k][0].copy();require(stat.S_ISREG(h[1]),'not a file '+k)
        else:
            path=''
            for part in k.split('/')[:-1]:
                path=(path+'/' if path else '')+part
                if path not in e:e[path]=([ino,0o40755,0,0,1,0,0,0,0,0,0,len(path)+1,0],b'');ino+=1
                require(stat.S_ISDIR(e[path][0][1]),'not directory '+path)
            h=[ino,0o100644,0,0,1,0,0,0,0,0,0,len(k)+1,0];ino+=1
        if mode is not None:h[1]=stat.S_IFREG|mode
        h[6]=len(v);e[k]=(h,v)
    def get(k):return e[k][1]
    def remove(k):require(k in e,'no entry '+k);del e[k]
    assets=D3/'overlay'/ROOT;ledger={}
    for path in sorted(assets.rglob('*')):
        if not path.is_file():continue
        k=str(path.relative_to(assets));v=path.read_bytes();put(k,v,0o755 if k.startswith('vendor/bin/') else 0o644);ledger[k]=sha(v)
    require(len(ledger)==53,'stage03');info['stage03']=ledger
    for name in ['init.recovery.ktm-touch.rc','init.recovery.fingerprint.rc','init.recovery.qcom.rc']:
        if name in e:require(get(name)==(prev.BASE/'reference'/ROOT/name).read_bytes(),'init base mismatch')
        put(name,(TREE/name).read_bytes(),0o750)
    # Do not start a Dodge-only audio stack. Keep its original device check intact.
    q=get('init.recovery.qcom.rc');l=q.index(b'# Audio mounts');r=q.index(b'on property:ro.crypto.state',l)
    q=q[:l]+b'# No automatic Dodge audio bootstrap on ktm.\n'+q[r:];q=replace_once(q,b'    start vendor.keymint-strongbox\n',b'');put('init.recovery.qcom.rc',q)
    # No foreign mobile-data project or NV image. Remove its disabled service too.
    init='system/etc/init/hw/init.rc';rc=get(init);start=rc.index(b'# Device trees optionally supply this provider');stop=rc.index(b'on early-init',start)
    require(rc[start:stop].count(b'service ')==1 and b'service aera-cellular ' in rc[start:stop],'cellular guard');put(init,rc[:start]+rc[stop:])
    for k in ['system/bin/aera-cellular-provider','system/etc/aera/mobile/23821/oplusstanvbk.img','system/etc/aera/mobile/23821']:remove(k)
    # Do not advertise StrongBox or Weaver HALs for hardware not present on the target.
    for k in list(e):
        if k.startswith('vendor/odm/') and (re.search(r'(?i)(?:weaver|strongbox|\.nxp\.|\.nxp$)',k) or k.endswith(('/manifest_oplus_keymint_aidl.xml','/secure_element-service.xml'))):remove(k)
    # Keep the Android credential stack. No authentication changes or lock-data modifications.
    # Preserve the donor C++ v35 linkage for device services; required source/target SONAMEs were audited.
    for k,compat in [('vendor/bin/hw/android.hardware.boot-service.qti','/vendor/lib64/libc++_v35.so'),('vendor/bin/hw/android.hardware.security.keymint-service-qti','libc++_v35.so'),('vendor/lib64/libqtikeymint.so',None)]:
        v,rec=vendor_hal(k,compat,work,get(k));put(k,v);info['hal'][k]=rec
    for k in ['vendor/bin/hw/android.hardware.gatekeeper-service-qti','vendor/lib64/hw/libqtigatekeeper.so','vendor/bin/qseecomd','vendor/lib64/libQSEEComAPI.so']:
        require(texts(fetch(k))==texts(get(k)),'incompatible HAL: '+k)
    require(texts(fetch('vendor/lib64/libc++.so'))==texts(get('vendor/lib64/libc++_v35.so')),'libc++ ABI')
    for src in ['/odm/bin/hw/vendor.oplus.hardware.biometrics.fingerprint@2.1-service_uff','/odm/lib64/vendor.oplus.hardware.commondcs-V1-ndk.so']:
        k=src.replace('/odm/','vendor/',1);v=Path(src).read_bytes();put(k,v,0o755 if '/bin/' in k else 0o644);info['hal'][k]={'source':src,'output':sha(v)}
    # Use slot-select from the existing flags; check actual phone labels, not guessed aliases.
    parts=set()
    for p in Path('/sys/class/block').iterdir():
        if re.fullmatch(r'sd[a-z]+\d+',p.name):parts.update(x.split('=',1)[1] for x in (p/'uevent').read_text().splitlines() if x.startswith('PARTNAME='))
    check=[]
    for x in (get(FLAGS)+b'\n'+get(FSTAB)).decode().splitlines():
        if not x.strip() or x.lstrip().startswith('#') or '/by-name/' not in x:continue
        name=x.split('by-name/')[1].split()[0];check.extend(name+s for s in (['_a','_b'] if 'slotselect' in x else ['']))
    require({'recovery_a','recovery_b','boot_a','boot_b','init_boot_a','init_boot_b'}<=set(check) and not set(check)-parts,'by-name mismatch '+repr(set(check)-parts));info['verified_labels']=sorted(set(check))
    for mount in [b'/data',b'/metadata']:
        def frow(v):return next(x.split() for x in v.splitlines() if x.strip() and not x.startswith(b'#') and len(x.split())>4 and x.split()[1]==mount)
        a=frow(get(FSTAB));b=frow(fetch('vendor/etc/fstab.qcom'));require(a[2]==b[2] and set(a[4].split(b','))==set(b[4].split(b',')),'FBE fstab mismatch '+repr(mount))
    # Never copy the vendor-only errors=panic option into a recovery fstab.
    p=get('prop.default');p=p.replace(b'dodge',b'ktm').replace(b'OnePlus 13',b'OnePlus Ace 6').replace(b'1749744156655',b'1796446010005');p+=b'\nro.ktm.port=UNOFFICIAL-Test1\nro.ktm.product=PLQ110\n'
    # New build identifier instead of reusing an official package identifier.
    tag=str(uuid.uuid5(uuid.NAMESPACE_DNS,'test1.ktm.PLQ110.aera.local')).encode();oldid=b'82429156-f16a-4daf-988e-181df6869ccc';put('prop.default',replace_once(p,oldid,tag));put('system/etc/aera.cfg',replace_once(get('system/etc/aera.cfg'),oldid,tag))
    require(b'dodge' not in get('prop.default') and b'ro.build.product=ktm' in get('prop.default'),'device props')
    v,info['literal_edits']=fixed(get(MAIN));put(MAIN,v);info['executable_sections']=texts(v);info['main_sha256']=sha(v)
    put('system/etc/ktm-port.txt',b'PLQ110 / OnePlus Ace 6 / ktm: unofficial binary bring-up Test 1.\nAERA core 42ed6b66. Not an official release. Not verified on hardware.\nNever use Dodge OTA images or audio/NV configuration on ktm.\n')
    # Refresh file inventories from real CPIO entries, including the prop file. No self-hash.
    put(META[0],('.\n'+'\n'.join(sorted(e))+'\n').encode());put(META[1],b''.join((sha(get(k))+'  ./'+k+'\n').encode() for k in sorted(e) if k!=META[1] and stat.S_ISREG(e[k][0][1])))
    info['removed']=sorted(orig.keys()-e.keys());info['added']=sorted(e.keys()-orig.keys());info['modified']=sorted(k for k in orig.keys()&e.keys() if e[k]!=orig[k]);info['entry_count']=len(e)
    print('entries',len(e),'changed/add/remove',len(info['modified']),len(info['added']),len(info['removed']),flush=True)
    a=pack(e);require(parse(a)==e,'CPIO roundtrip');compressed=roundtrip(a,12);ram=work/'ramdisk.lz4';ram.open('xb').write(compressed);size=len(compressed);require(size+4096+69632<len(stock),'capacity');print('ramdisk',size,flush=True)
    osver=struct.unpack_from('<I',stock,16)[0];major,minor,patch=osver>>25,(osver>>18)&127,(osver>>11)&127;year,month=((osver>>4)&127)+2000,osver&15
    image=out/OUTNAME
    tool('mkbootimg','--header_version','4','--pagesize','4096','--os_version',f'{major}.{minor}.{patch}','--os_patch_level',f'{year:04d}-{month:02d}-01','--ramdisk',ram,'--output',image)
    unsigned=image.read_bytes();require(unsigned[:12]==stock[:12] and unsigned[16:4096]==stock[16:4096] and unsigned[4096:4096+size]==compressed,'header mismatch')
    # An ordinary untrusted AVB hash descriptor like the uploaded donor; no OEM key or modified vbmeta flags.
    rb=struct.unpack_from('>Q',stock,struct.unpack_from('>Q',stock,len(stock)-44)[0]+112)[0];require(rb==1,'unexpected rollback index')
    tool('avbtool','add_hash_footer','--image',image,'--partition_name','recovery','--partition_size',len(stock),'--hash_algorithm','sha256','--algorithm','NONE','--rollback_index',rb,'--salt',sha(unsigned)[:32],'--prop','com.android.build.recovery.fingerprint:aera/ktm/ktm:16/BP2A.250605.031.A2/Test1:eng/test-keys')
    final=image.read_bytes();require(len(final)==len(stock) and final[-64:-60]==b'AVBf' and ramdisk(final)==a,'output verification');require(parse(ramdisk(final))==e,'all contents')
    avb=tool('avbtool','info_image','--image',image);(out/'avb-info.txt').open('x').write(avb)
    require(re.search(r'Algorithm:\s+NONE',avb) and re.search(r'Partition Name:\s+recovery',avb),'AVB info')
    unpack=work/'independent';txt=tool('unpack_bootimg','--boot_img',image,'--out',unpack);(out/'boot-info.txt').open('x').write(txt);require((unpack/'ramdisk').read_bytes()==compressed,'AOSP unpack mismatch')
    info.update({'image_sha256':sha(final),'image_size':len(final),'ramdisk_size':size,'unsigned_payload_size':len(unsigned),'avb_algorithm':'NONE','rollback_index':rb,'avb_flags':0,'ramdisk_sha256':sha(compressed),'all_entries_roundtrip':True})
    (out/'port.json').open('x').write(json.dumps(info,indent=2,ensure_ascii=False)+'\n');(out/'SHA256SUMS').open('x').write(sha(final)+'  '+image.name+'\n');print('complete',image.name,len(final),sha(final))
if __name__=='__main__':
    try:build(sys.argv[1])
    except sp.CalledProcessError as e:
        print(e.stdout if e.stdout else str(e));raise
