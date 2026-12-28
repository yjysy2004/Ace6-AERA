import os,sys,subprocess,json,stat,struct
from pathlib import Path
from switch import patch
from r5f.image import sha,require,ramdisk,parse,pack,roundtrip
if not __debug__: raise RuntimeError('Do not disable assertions')
base=Path(sys.argv[1]).read_bytes(); out=Path(sys.argv[2]).resolve()
require(sha(base)=='a3231f820a12b09236ebdb8edb64b04265eb4567f0c462c859f62f51821ceadd','R5e SHA mismatch')
# R2 beta3 kernel release uses the same original ge106 vendor_dlkm modules.
R2_RELEASE='6.6.118-android15-8-ace6-r2-daily-root-4k'
GE_RELEASE='6.6.118-android15-8-ge10635625ae9-abogki577807702-4k'
tool=Path(__file__).resolve().parent/'r5f/avbtool.py'
require(sha(tool.read_bytes())=='e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b','avbtool SHA mismatch')
out.mkdir(exist_ok=True); img=out/'recovery.img'
def avb(*args):return subprocess.check_output([sys.executable,'-B',str(tool),*args],env=dict(os.environ,TMPDIR=str(out)),cwd=out,text=True)
def save(name,text):
    with (out/name).open('x') as f:f.write(text)
original=parse(ramdisk(base));e=dict(original)
main='system/bin/recovery';label='system/etc/ktm-port.txt';manifest='ramdisk-files.sha256sum'
def put(k,v):
    h=e[k][0].copy();h[6]=len(v);e[k]=(h,v)
require(sha(e[main][1])=='4360dda5f362c1ac0ad60fd00e8887b53120604ddbc693d659265d6c3c4b0aef','unexpected main')
put(main,patch(e[main][1]))
provider='system/bin/aera-cellular-provider'
require(sha(e[provider][1])=='847403b1b72ea87efa961ba338e5f7bc111440d8ca9730d3ba70d3a0ce65196a','unexpected provider input')
compiled=Path('provider-out/provider').read_bytes()
require(compiled[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',compiled,18)[0]==183 and compiled!=e[provider][1], 'invalid or stale Android provider')
put(provider,compiled)
newdir='vendor/aera-network/modules/'+R2_RELEASE
newfile=newdir+'/load-order.txt'
if newdir not in e:
    ino=max(h[0] for h,_ in e.values())+1
    e[newdir]=([ino,stat.S_IFDIR|0o755,0,0,1,0,0,0,0,0,0,len(newdir)+1,0],b'')
    ino+=1
    h=[ino,stat.S_IFREG|0o644,0,0,1,0,len(e['vendor/aera-network/modules/'+GE_RELEASE+'/load-order.txt'][1]),0,0,0,0,len(newfile)+1,0]
    e[newfile]=(h,e['vendor/aera-network/modules/'+GE_RELEASE+'/load-order.txt'][1])
    require(b'cnss2.ko|cnss2' in e[newfile][1] and b'wlan_firmware_service.ko|wlan_firmware_service' in e[newfile][1],'bad beta3 load-order')
put('ramdisk-files.txt',('.'+'\n'+'\n'.join(sorted(e))+'\n').encode())
put(label,e[label][1].split(b'5G trial 2:')[0].replace(b'Test 6 R5e',b'Test 6 R5i')+b'R5i: retries transient data calls (CM_UE_RAT_CHANGE); operator name falls back to MCC/MNC; RAT mode 0x5c with readback; R2 beta3 load-order kept. Untested on hardware.\n')
put(manifest,b''.join((sha(v)+'  ./'+k+'\n').encode() for k,(h,v) in sorted(e.items()) if k!=manifest and stat.S_ISREG(h[1])))
raw=pack(e);compressed=roundtrip(raw,12);del raw
header=bytearray(base[:4096]);struct.pack_into('<I',header,12,len(compressed))
unsigned=bytes(header)+compressed+bytes(-len(compressed)%4096);del compressed
size=str(len(base));limit=int(avb('add_hash_footer','--partition_size',size,'--calc_max_image_size'))
require(len(unsigned)<=limit,'oversize')
with img.open('xb') as f:f.write(unsigned)
avb('add_hash_footer','--image',str(img),'--partition_name','recovery','--partition_size',size,'--algorithm','NONE','--hash_algorithm','sha256','--rollback_index','1','--salt',sha(unsigned)[:32],'--prop','com.android.build.recovery.fingerprint:aera/ktm/ktm:16/BP2A.250605.031.A2/Test6-R5i:eng/test-keys')
save('avb-verify.txt',avb('verify_image','--image',str(img)));save('avb-info.txt',avb('info_image','--image',str(img)))
final=img.read_bytes();require(len(final)==len(base) and final.startswith(unsigned),'image layout')
require(parse(ramdisk(final))==e,'ramdisk verification')
changes=sorted(k for k in e.keys()|original.keys() if e.get(k)!=original.get(k));require(changes==sorted([main,provider,label,manifest,'ramdisk-files.txt',newdir,newfile]),'unexpected change')
info=dict(name='Test6-R5i',base_sha256=sha(base),sha256=sha(final),size=len(final),headroom=limit-len(unsigned),provider_sha256=sha(compiled),ui_source_rebuilt=False,hardware_tested=False,kernel_package='Ace6-R2-daily-root-beta3-AnyKernel3.zip',kernel_release=R2_RELEASE,network_module_pack=newfile,changes=changes)
save('port.json',json.dumps(info,indent=2)+'\n');save('SHA256SUMS',sha(final)+'  recovery.img\n');print(info)
