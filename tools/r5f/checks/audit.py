import os,sys,stat,struct,subprocess as sp,tempfile,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from r5f.image import parse,ramdisk,sha
from switch import CALL,CAVE,CODE,BRANCH,ORIGINAL
if not __debug__:raise RuntimeError('assertions required')
img=Path(sys.argv[1]).read_bytes();e=parse(ramdisk(img));failed=[];lines=['## R5i 镜像检查','',f'SHA-256 `{sha(img)}` · {len(e)} 个条目。文件和配置检查不代表硬件已通过。','']
def data(k):return e[k][1]
def check(label,func):
    try:func();lines.append('- PASS '+label)
    except Exception as ex:lines.append('- FAIL '+label+': '+repr(ex)[:170]);failed.append(label)
def manifest():
    k='ramdisk-files.sha256sum'
    assert data(k)==b''.join((sha(v)+'  ./'+n+'\n').encode() for n,(h,v) in sorted(e.items()) if n!=k and stat.S_ISREG(h[1]))
    assert len(img)==104857600
    assert data('ramdisk-files.txt').decode().splitlines()==['.']+sorted(e)
def hook():
    b=data('system/bin/recovery');assert b[CALL:CALL+4]==BRANCH and b[CAVE:CAVE+len(CODE)]==CODE
    assert b[ORIGINAL:ORIGINAL+4].hex()=='ff0307d1' and b[0x89bae0:0x89bae4].hex()=='97e9f997'
    assert struct.unpack_from('<QQ',b,0x108)==(CAVE+len(CODE)-0x5b4000,)*2
    assert sha(data('system/bin/aera-mobile-apn'))=='730c23e7027514f0ae5d158a7ba501f016ad903ec750c02dd17ad27406396c1a'
    provider=data('system/bin/aera-cellular-provider')
    assert provider==Path('provider-out/provider').read_bytes() and sha(provider)!='847403b1b72ea87efa961ba338e5f7bc111440d8ca9730d3ba70d3a0ce65196a'
    assert b'data call interrupted (%s); retrying' in provider
    assert b'RAT mode readback 0x%x (%s)' in provider
    assert b'operator name unavailable (MCC %u MNC %u)' in provider
    lines.append('- provider SHA-256 `'+sha(provider)+'`；使用本次 NDK 编译结果。UI 主程序仍来自 R5e 加切卡补丁。')
def elf(names):
    for name in names.split():
        k='system/bin/'+name;v=data(k);assert stat.S_ISREG(e[k][0][1]) and e[k][0][1]&0o111,k
        assert v[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',v,18)[0]==183,k
        ph=struct.unpack_from('<Q',v,32)[0];sz,count=struct.unpack_from('<HH',v,54);assert count>0 and sz==56
        for i in range(count):
            t,_,off,_,_,size=struct.unpack_from('<IIQQQQ',v,ph+i*sz);assert off+size<=len(v),k
            if t==3:assert v[off:off+size].strip(b'\0').decode().lstrip('/') in e,k
def network():
    for name in 'aera-mobile-apn-prepare aera-wifi-prepare aera-cellular-launch aera-slot-mounts aera-wlan-wait'.split():
        sp.run(['bash','-n'],input=data('system/bin/'+name),check=True)
    for key,value in [('init.recovery.qcom.rc',b'start aera-mobile-apn-prepare'),('init.recovery.wifi.rc',b'service wpa_supplicant /system/bin/wpa_supplicant'),('system/etc/init/hw/init.rc',b'service aera-cellular /system/bin/aera-cellular-launch'),('system/bin/aera-cellular-launch',b'exec /system/bin/aera-cellular-provider')]:assert value in data(key),key
    for name in 'libsqlite.so libc++_shared.so libtwrpmtp-ffs.so'.split():assert data('system/lib64/'+name)[:4]==b'\x7fELF'
    profiles=sorted(k.split('/')[-2] for k in e if k.startswith('vendor/aera-network/modules/') and k.endswith('/load-order.txt') and data(k).strip())
    ge='6.6.118-android15-8-ge10635625ae9-abogki577807702-4k';r2='6.6.118-android15-8-ace6-r2-daily-root-4k'
    lines.append('- Wi-Fi 加载清单：'+', '.join(profiles));assert ge in profiles and r2 in profiles
    assert data('vendor/aera-network/modules/'+r2+'/load-order.txt')==data('vendor/aera-network/modules/'+ge+'/load-order.txt')
    lines.append('- R2 beta3 内核 release `'+r2+'` 使用与 ge106 相同的网络模块加载清单（'+str(len(data('vendor/aera-network/modules/'+r2+'/load-order.txt').splitlines()))+' 项）。')
def partitions():
    f=data('system/etc/recovery.fstab').decode().splitlines();flags=data('system/etc/twrp.flags').decode().splitlines()
    for k in ['/data','/metadata','/vendor_dlkm','/system_dlkm']:
        assert any(x.split()[1:2]==[k] for x in f),k
    assert any(x.split()[1:3]==['/data','f2fs'] and 'fileencryption=' in x and 'keydirectory=/metadata/' in x for x in f)
    for k in ['/boot','/recovery']:assert any(x.split()[:2]==[k,'emmc'] and 'slotselect' in x and 'flashimg=1' in x for x in flags),k
def wifi():
    # Scope: package selection and load request order on a mock root.
    # Real module signature/vermagic checks and hardware probe are untested.
    r2='6.6.118-android15-8-ace6-r2-daily-root-4k'
    order=data('vendor/aera-network/modules/'+r2+'/load-order.txt')
    rows=[x for x in order.splitlines() if x.strip()]
    assert rows and all(len(x.split(b'|'))==2 and x.split(b'|')[0].endswith(b'.ko') for x in rows)
    script=data('system/bin/aera-wifi-prepare').decode()
    lines_to_sub=[('/system/bin/aera-slot-mounts','./slot-mounts.sh'),('/sbin/busybox','./bin/busybox'),('/tmp/','./tmp/'),('/vendor/aera-network/modules','./modules'),('/vendor_dlkm/lib/modules','./vendor_dlkm'),('/system_dlkm/lib/modules','./system_dlkm'),('/sys/module','./sys/module'),('/sys/class/net/wlan0','./sys/class/net/wlan0'),('/sys/bus/platform/drivers/cnss2/b0000000.qcom,cnss-kiwi/fs_ready','./sys/bus/platform/drivers/cnss2/b0000000.qcom,cnss-kiwi/fs_ready'),('/proc/sys/kernel/osrelease','./proc/sys/kernel/osrelease')]
    for a,b in lines_to_sub:script=script.replace(a,b)
    script=script.replace('PATH=/system/bin:/sbin','PATH="$PWD/bin:$PATH"')
    script=script.replace('if [ -x ./bin/busybox ]; then\n                ./bin/busybox insmod "$path" 2>/dev/null\n            else','if [ -x ./bin/busybox ]; then\n                ./bin/busybox insmod "$path" 2>/dev/null\n            elif false; then')
    assert not re.search(r'(?<![.\w])/(?:vendor|sys|proc|tmp)/',script),'absolute path left after mock rewrite'
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        (d/'tmp').mkdir();(d/'sys/module').mkdir(parents=True);(d/'sys/class/net').mkdir(parents=True);(d/'sys/bus/platform/drivers/cnss2/b0000000.qcom,cnss-kiwi').mkdir(parents=True)
        (d/'sys/bus/platform/drivers/cnss2/b0000000.qcom,cnss-kiwi/fs_ready').write_text('')
        (d/'proc/sys/kernel').mkdir(parents=True);(d/'proc/sys/kernel/osrelease').write_text(r2+'\n')
        # Copy every pack's manifest; no .ko in the pack, as in the image.
        for prof in ('6.6.118-android15-8-ge10635625ae9-abogki577807702-4k',r2):
            pd=d/'modules'/prof;pd.mkdir(parents=True);(pd/'load-order.txt').write_text(order.decode())
        (d/'vendor_dlkm').mkdir();(d/'system_dlkm').mkdir();(d/'bin').mkdir()
        for row in rows:
            name=row.split(b'|')[0].decode();(d/'vendor_dlkm'/name).write_text('')
        (d/'bin/busybox').write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$PWD/insmod.log"\nexit 0\n');(d/'bin/busybox').chmod(0o755)
        (d/'slot-mounts.sh').write_text('slot=_b\nmount_firmware(){ return 0; }\nmount_read_only(){ return 0; }\n')
        mock='setprop(){ printf "%s=%s\\n" "$1" "$2" >> "$PWD/props.log"; }\n'
        r=sp.run(['bash'],cwd=d,input=mock+script,text=True,timeout=20,capture_output=True)
        assert r.returncode==0,(r.returncode,r.stderr[-400:])
        log=(d/'tmp/recovery.log').read_text();props=(d/'props.log').read_text()
        try:calls=(d/'insmod.log').read_text().splitlines()
        except FileNotFoundError:calls=[]
        assert len(calls)==len(rows) and all(x.startswith('insmod ') for x in calls),(len(calls),len(rows),calls[:2])
        assert 'module pack: ./modules/'+r2 in log,log[-500:]
        node=d/'sys/bus/platform/drivers/cnss2/b0000000.qcom,cnss-kiwi/fs_ready'
        node.chmod(0o600)  # the service itself sets mode 222; restore read access for this assertion
        assert 'wrote cnss-kiwi fs_ready' in log and node.read_text()=='1\n'
        assert 'ctl.start=aera-cellular' in props and 'ctl.start=aera-wlan-ready' in props
def prefs():
    script=data('system/bin/aera-mobile-apn-prepare').decode()
    script=script.replace('PATH=/system/bin:/sbin','PATH=/usr/bin:/bin').replace('/tmp/','./').replace('/system/bin/aera-mobile-apn','probe')
    script=re.sub(r'^db=.*$','db=fixture.db',script,flags=re.M);script=re.sub(r'^prefs=.*$','prefs=fixture.conf',script,flags=re.M)
    assert '/data/' not in script
    mock='''probe(){ printf 'apn0=ctnet\\napn1=3gnet\\napn2=ctnet\\n'; }
setprop(){ printf '%s' "$2" > "$1"; }
getprop(){ cat "$1"; }
'''
    for sub,old,want in [(0,'','ctnet'),(1,'','3gnet'),(2,'','ctnet'),(2,'manual','manual'),(1,None,'3gnet')]:
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'fixture.conf';(Path(td)/'fixture.db').touch();p.write_text(f'ok=yes\nmobile_subscription={sub}\n'+('' if old is None else f'mobile_apn={old}\n'))
            sp.run(['bash'],cwd=td,input=mock+script,text=True,timeout=5,check=True)
            assert p.read_text()==f'ok=yes\nmobile_subscription={sub}\nmobile_apn={want}\n'
            assert [(Path(td)/f'sys.aera.mobile.auto.apn{i}').read_text() for i in range(3)]==['ctnet','3gnet','ctnet']
check('分区大小、文件清单与逐文件 SHA-256',manifest);check('实际切卡指令、旧钩子移除及网络程序版本',hook)
for title,names in [('网络','aera-mobile-apn aera-cellular-provider wpa_cli wpa_supplicant'),('OTA / FastbootD / 7za','update_engine_sideload aera-otaripper fastbootd 7za'),('ADB / sideload / recovery','adbd minadbd recovery')]:check('ELF 结构、执行权限与解释器：'+title,lambda:elf(names))
check('网络启动脚本、服务及运行库',network);check('A/B、FBE、动态模块分区配置',partitions)
if '--mock' in sys.argv:
    check('镜像 APN 脚本模拟：默认、双卡、手填、字段缺失',prefs)
    check('beta3 内核 Wi-Fi 模块加载脚本模拟',wifi)
lines+=['','## 待实机 / 未覆盖','- 启动与解密、触摸和指纹；Wi-Fi 驱动/关联、蜂窝注册、真实联网、5G、切卡是否重启及中文显示。','- USB 枚举、MTP、ADB、FastbootD、实际 OTA 写入、备份恢复和刷写均未执行。','- 未运行 LVGL 全界面或 AOSP 专用测试。不要仅凭本报告刷写或擦除。']
text='\n'.join(lines)+'\n';print(text);Path('image.md').write_text(text)
if failed:sys.exit(str(failed))
