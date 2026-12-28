#!/usr/bin/env python3
"""Finalize the Test1 engineering image, using exact PLQ110 version sources. Host files only."""
from build_test1 import *
import verify_test1 as audit

def finalize():
    source=HERE/'Test1';src=(source/OUTNAME).read_bytes();info=json.loads((source/'port.json').read_bytes());require(sha(src)==info['image_sha256']=='95341987ab53b48df6dcc8dc4246dd2ac8e7adf941a94723b4fe8807ba0fb4ea','internal candidate changed')
    for k,h in TOOLS.items():require(sha((HERE/'aosp'/k).read_bytes())==h,'tool '+k)
    stock=STOCK.read_bytes();require(sha(stock)==info['stock_sha256'],'stock')
    sysprops=Path('/system/build.prop').read_bytes();ven=fetch('vendor/build.prop')
    def value(blob,key):
        values=[x.split(b'=',1)[1] for x in blob.splitlines() if x.startswith(key+b'=')];require(len(values)==1,key.decode());return values[0]
    rel=value(sysprops,b'ro.build.version.release');patch=value(sysprops,b'ro.build.version.security_patch');vp=value(ven,b'ro.vendor.build.security_patch');require((rel,patch,vp)==(b'17',b'2026-12-01',b'2026-12-01'),'target mismatch')
    stage=parse(ramdisk(src));e=dict(stage)
    def update(k,v):
        header=e[k][0].copy();header[6]=len(v);e[k]=(header,v)
    p=stage['prop.default'][1];prep='vendor/bin/prepdecrypt.sh';script=stage[prep][1]
    require(p.count(b'2099-12-31')==2 and p.count(b'99.87.36')==12,'property set')
    # Replace the placeholder global Android release used for decrypt, and distinguish the actual AERA SDK 36 base.
    for name in [b'ro.build.version.release',b'ro.build.version.release_or_codename']:
        p=replace_once(p,name+b'=99.87.36\n',name+b'='+rel+b'\n')
    p=p.replace(b'99.87.36',b'16').replace(b'2099-12-31',patch)
    for name in [b'ro.product.first_api_level',b'ro.board.first_api_level',b'ro.board.api_level']:
        p=replace_once(p,name+b'='+value(p,name)+b'\n',name+b'='+value(ven,name)+b'\n')
    script=replace_once(script,b'osver_twrp="99.87.36"',b'osver_twrp="'+rel+b'"');script=replace_once(script,b'patchlevel_twrp="2099-12-31"',b'patchlevel_twrp="'+patch+b'"')
    require(b'2099-12-31' not in p+script and b'99.87.36' not in p+script and value(p,b'ro.build.version.sdk')==b'36','placeholder guard');sp.run(['bash','--noprofile','--norc','-n'],input=script,check=True)
    update(prep,script);update('prop.default',p);update(META[1],b''.join((sha(e[k][1])+'  ./'+k+'\n').encode() for k in sorted(e) if k!=META[1] and stat.S_ISREG(e[k][0][1])))
    delta=sorted(k for k in e if e[k]!=stage[k]);require(set(delta)=={prep,'prop.default',META[1]},'extra changes')
    info['modified']=sorted(set(info['modified'])|set(delta));info['version_sources']={'system_release':rel.decode(),'system_patch':patch.decode(),'vendor_patch':vp.decode(),'recovery_sdk':36,'source':'local /system/build.prop + stock vendor.img','boot_header':'stock recovery v4, 15.0.0, 2026-12','only_changes_from_first_pass':delta,'test1_internal_sha256':sha(src)}
    a=pack(e);require(parse(a)==e,'newc round trip');compressed=roundtrip(a,12);out=HERE/'交付';out.mkdir(exist_ok=False);work=HERE/'final-checks';work.mkdir(exist_ok=False);os.environ.update({'TMPDIR':str(work),'PYTHONDONTWRITEBYTECODE':'1','LC_ALL':'C'})
    def tool(n,*args):return sp.check_output([sys.executable,'-B',str(HERE/'aosp'/(n+'.py')),*map(str,args)],cwd=work,stderr=sp.STDOUT).decode()
    ram=work/'final.lz4';ram.open('xb').write(compressed);img=out/'recovery.img'
    tool('mkbootimg','--header_version','4','--pagesize','4096','--os_version','15.0.0','--os_patch_level','2026-12-01','--ramdisk',ram,'--output',img)
    unsigned=img.read_bytes();maxsz=int(tool('avbtool','add_hash_footer','--partition_size',len(stock),'--calc_max_image_size'));require(len(unsigned)<=maxsz and unsigned[:12]==stock[:12] and unsigned[16:4096]==stock[16:4096] and unsigned[4096:4096+len(compressed)]==compressed,'header/size')
    tool('avbtool','add_hash_footer','--image',img,'--partition_name','recovery','--partition_size',len(stock),'--hash_algorithm','sha256','--algorithm','NONE','--rollback_index',info['rollback_index'],'--salt',sha(unsigned)[:32],'--prop','com.android.build.recovery.fingerprint:aera/ktm/ktm:16/BP2A.250605.031.A2/Test1:eng/test-keys')
    final=img.read_bytes();require(len(final)==len(stock) and ramdisk(final)==a,'boot check');avb=tool('avbtool','info_image','--image',img);verification=tool('avbtool','verify_image','--image',img);(out/'avb-info.txt').open('x').write(avb+'\n'+verification)
    unpack=work/'unpacked';txt=tool('unpack_bootimg','--boot_img',img,'--out',unpack);(out/'boot-info.txt').open('x').write(txt);require((unpack/'ramdisk').read_bytes()==compressed,'ramdisk unpack mismatch')
    info.update({'image_sha256':sha(final),'image_size':len(final),'ramdisk_size':len(compressed),'unsigned_payload_size':len(unsigned),'avb_max_payload':maxsz,'remaining_before_avb_limit':maxsz-len(unsigned),'ramdisk_sha256':sha(compressed),'offline_only':True,'hardware_tested':False})
    (out/'port.json').open('x').write(json.dumps(info,indent=2,ensure_ascii=False)+'\n');audit.OUTNAME=img.name;report=audit.verify(out);require(not report['unresolved'] and all(report['unchanged_features'].values()),'service dependencies or core component change');(out/'independent.json').open('x').write(json.dumps(report,indent=2)+'\n')
    (out/'SHA256SUMS').open('x').write(sha(final)+'  recovery.img\n');sp.run(['sha256sum','-c','SHA256SUMS'],cwd=out,check=True);print('final',sha(final),len(final),len(compressed),len(unsigned),maxsz-len(unsigned),verification)
if __name__=='__main__':
    try:finalize()
    except sp.CalledProcessError as err:
        print(err.stdout);raise
