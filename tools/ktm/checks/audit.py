#!/usr/bin/env python3
"""Audit the built KTM image against image-manifest.json."""
import json
import os
import re
import stat
import struct
import subprocess as sp
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from image import parse, ramdisk, sha  # noqa: E402
import sim_apn_shim  # noqa: E402

MANIFEST = json.loads((Path(__file__).resolve().parents[1] / "image-manifest.json").read_text(encoding="utf-8"))
IMAGE = Path(sys.argv[1]).read_bytes()
ENTRIES = parse(ramdisk(IMAGE))
FAILED = []
LINES = [
    f"## {MANIFEST['name']} 镜像检查",
    "",
    f"SHA-256 `{sha(IMAGE)}` · {len(ENTRIES)} 个条目。文件和配置检查不代表硬件已通过。",
    "",
]


def data(path):
    return ENTRIES[path][1]


def check(label, func):
    try:
        func()
        LINES.append("- PASS " + label)
    except Exception as exc:  # keep checking the rest of the image
        LINES.append("- FAIL " + label + ": " + repr(exc)[:170])
        FAILED.append(label)


def shim():
    binary = data(MANIFEST["shim"]["path"])
    assert binary[sim_apn_shim.CALL : sim_apn_shim.CALL + 4] == sim_apn_shim.BRANCH
    assert binary[sim_apn_shim.CAVE : sim_apn_shim.CAVE + len(sim_apn_shim.CODE)] == sim_apn_shim.CODE
    assert binary[sim_apn_shim.ORIGINAL : sim_apn_shim.ORIGINAL + 4].hex() == "ff0307d1"
    assert data("system/bin/aera-mobile-apn-prepare").startswith(b"#!/system/bin/sh")
    LINES.append("- 自动切卡 APN shim 已应用；APN 助手/脚本来自源码；recovery 主程序来自固定底包加单一 shim。")


def manifest():
    path = "ramdisk-files.sha256sum"
    assert data(path) == b"".join(
        (sha(v) + "  ./" + n + "\n").encode()
        for n, (h, v) in sorted(ENTRIES.items())
        if n != path and stat.S_ISREG(h[1])
    )
    assert len(IMAGE) == MANIFEST["output"]["size"]
    assert data("ramdisk-files.txt").decode().splitlines() == ["."] + sorted(ENTRIES)


def overlay():
    for item in MANIFEST["overlay"]:
        target = item["path"]
        source = ROOT / item["source"]
        assert source.is_file(), "missing source " + item["source"]
        assert data(target) == source.read_bytes(), "image/source mismatch: " + target
        mode = int(item["mode"], 8)
        assert (ENTRIES[target][0][1] & 0o7777) == mode, "mode mismatch: " + target



def elf(names):
    for name in names.split():
        path = "system/bin/" + name
        blob = data(path)
        assert stat.S_ISREG(ENTRIES[path][0][1]) and ENTRIES[path][0][1] & 0o111, path
        assert blob[:6] == b"\x7fELF\x02\x01" and struct.unpack_from("<H", blob, 18)[0] == 183, path
        ph = struct.unpack_from("<Q", blob, 32)[0]
        size, count = struct.unpack_from("<HH", blob, 54)
        assert count > 0 and size == 56
        for i in range(count):
            typ, _, off, _, _, length = struct.unpack_from("<IIQQQQ", blob, ph + i * size)
            assert off + length <= len(blob), path
            if typ == 3:
                assert blob[off : off + length].strip(b"\0").decode().lstrip("/") in ENTRIES, path


def network():
    for name in "aera-mobile-apn-prepare aera-wifi-prepare aera-cellular-launch aera-slot-mounts aera-wlan-wait".split():
        sp.run(["bash", "-n"], input=data("system/bin/" + name), check=True)
    for path, value in [
        ("init.recovery.qcom.rc", b"start aera-mobile-apn-prepare"),
        ("init.recovery.wifi.rc", b"service wpa_supplicant /system/bin/wpa_supplicant"),
        ("system/etc/init/hw/init.rc", b"service aera-cellular /system/bin/aera-cellular-launch"),
        ("system/bin/aera-cellular-launch", b"exec /system/bin/aera-cellular-provider"),
    ]:
        assert value in data(path), path
    for name in "libsqlite.so libc++_shared.so libtwrpmtp-ffs.so".split():
        assert data("system/lib64/" + name)[:4] == b"\x7fELF"
    profiles = sorted(
        k.split("/")[-2]
        for k in ENTRIES
        if k.startswith("vendor/aera-network/modules/") and k.endswith("/load-order.txt") and data(k).strip()
    )
    ge = "6.6.118-android15-8-ge10635625ae9-abogki577807702-4k"
    r2 = "6.6.118-android15-8-ace6-r2-daily-root-4k"
    uwu = "6.6.142-android15-8-4k-uwu"
    LINES.append("- Wi-Fi 加载清单：" + ", ".join(profiles))
    assert ge in profiles and r2 in profiles and uwu in profiles
    order = data("vendor/aera-network/modules/" + r2 + "/load-order.txt")
    assert order == data("vendor/aera-network/modules/" + ge + "/load-order.txt")
    rows = order.splitlines()
    assert len(rows) == 45 and all(len(row.split(b"|")) == 2 and row.split(b"|")[0].endswith(b".ko") for row in rows)
    LINES.append("- R2 beta3 内核 release `" + r2 + "` 复用 ge106 的 45 项加载清单。")


def prefs():
    script = data("system/bin/aera-mobile-apn-prepare").decode()
    script = script.replace("PATH=/system/bin:/sbin", "PATH=/usr/bin:/bin").replace("/tmp/", "./")
    script = script.replace("/system/bin/aera-mobile-apn", "probe")
    script = re.sub(r"^db=.*$", "db=fixture.db", script, flags=re.M)
    script = re.sub(r"^prefs=.*$", "prefs=fixture.conf", script, flags=re.M)
    assert "/data/" not in script
    mock = """probe(){ printf 'apn0=ctnet\napn1=3gnet\napn2=ctnet\n'; }
setprop(){ printf '%s' "$2" > "$1"; }
getprop(){ cat "$1"; }
"""
    for sub, old, want in [
        (0, "", "ctnet"), (1, "", "3gnet"), (2, "", "ctnet"),
        (2, "manual", "manual"), (1, None, "3gnet"),
    ]:
        with tempfile.TemporaryDirectory() as td:
            prefs_path = Path(td) / "fixture.conf"
            (Path(td) / "fixture.db").touch()
            prefs_path.write_text("ok=yes\nmobile_subscription={}\n".format(sub)
                                  + ("" if old is None else "mobile_apn={}\n".format(old)))
            sp.run(["bash"], cwd=td, input=mock + script, text=True, timeout=5, check=True)
            assert prefs_path.read_text() == "ok=yes\nmobile_subscription={}\nmobile_apn={}\n".format(sub, want)


def removed():
    for path in MANIFEST.get("remove", []):
        assert path not in ENTRIES, "not removed: " + path
    for path in ("init.recovery.ktm-touch.rc", "vendor/bin/ktm-touchDaemon",
                 "vendor/bin/touchDaemon", "vendor/lib64/ktm-touch",
                 "vendor/bin/hw/vendor-oplus-hardware-touch-V2-service",
                 "vendor/bin/hw/vendor-oplus-hardware-touch-V2-hbp5-service"):
        assert path not in ENTRIES, "old touch remains: " + path
    assert "vendor/odm/bin/hw/vendor-oplus-hardware-touch-V2-hbp5-service" in ENTRIES
    assert "vendor/odm/etc/init/vendor-oplus-hardware-touch-V2-hbp5-service.rc" in ENTRIES
    assert "vendor/aera-touch-uwu/bin/hw/vendor-oplus-hardware-touch-V2-hbp5-service" in ENTRIES
    assert "system/bin/aera-touch-select.sh" in ENTRIES


def partitions():
    table = data("system/etc/recovery.fstab").decode().splitlines()
    flags = data("system/etc/twrp.flags").decode().splitlines()
    for name in ["/data", "/metadata", "/vendor_dlkm", "/system_dlkm"]:
        assert any(x.split()[1:2] == [name] for x in table), name
    assert any(
        x.split()[1:3] == ["/data", "f2fs"] and "fileencryption=" in x and "keydirectory=/metadata/" in x
        for x in table
    )
    for name in ["/boot", "/recovery"]:
        assert any(x.split()[:2] == [name, "emmc"] and "slotselect" in x and "flashimg=1" in x for x in flags), name


def wifi():
    # Scope: package selection and load request order on a mock root.
    # Real module signature/vermagic checks and hardware probe are untested.
    r2 = "6.6.118-android15-8-ace6-r2-daily-root-4k"
    order = data("vendor/aera-network/modules/" + r2 + "/load-order.txt")
    rows = [x for x in order.splitlines() if x.strip()]
    script = data("system/bin/aera-wifi-prepare").decode()
    replacements = [
        ("/system/bin/aera-slot-mounts", "./slot-mounts.sh"),
        ("/sbin/busybox", "./bin/busybox"),
        ("/tmp/", "./tmp/"),
        ("/vendor/aera-network/modules", "./modules"),
        ("/vendor_dlkm/lib/modules", "./vendor_dlkm"),
        ("/system_dlkm/lib/modules", "./system_dlkm"),
        ("/sys/module", "./sys/module"),
        ("/sys/class/net/wlan0", "./sys/class/net/wlan0"),
        (
            "/sys/bus/platform/drivers/cnss2/b0000000.qcom,cnss-kiwi/fs_ready",
            "./sys/bus/platform/drivers/cnss2/b0000000.qcom,cnss-kiwi/fs_ready",
        ),
        ("/proc/sys/kernel/osrelease", "./proc/sys/kernel/osrelease"),
    ]
    for old, new in replacements:
        script = script.replace(old, new)
    script = script.replace("PATH=/system/bin:/sbin", 'PATH="$PWD/bin:$PATH"')
    script = script.replace(
        "if [ -x ./bin/busybox ]; then\n                ./bin/busybox insmod \"$path\" 2>/dev/null\n            else",
        "if [ -x ./bin/busybox ]; then\n                ./bin/busybox insmod \"$path\" 2>/dev/null\n            elif false; then",
    )
    assert not re.search(r"(?<![.\w])/(?:vendor|sys|proc|tmp)/", script), "absolute path left after mock rewrite"
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "tmp").mkdir()
        (root / "sys/module").mkdir(parents=True)
        (root / "sys/class/net").mkdir(parents=True)
        node = root / "sys/bus/platform/drivers/cnss2/b0000000.qcom,cnss-kiwi/fs_ready"
        node.parent.mkdir(parents=True)
        node.write_text("")
        (root / "proc/sys/kernel").mkdir(parents=True)
        (root / "proc/sys/kernel/osrelease").write_text(r2 + "\n")
        for profile in ("6.6.118-android15-8-ge10635625ae9-abogki577807702-4k", r2):
            target = root / "modules" / profile
            target.mkdir(parents=True)
            (target / "load-order.txt").write_text(order.decode())
        (root / "vendor_dlkm").mkdir()
        (root / "system_dlkm").mkdir()
        (root / "bin").mkdir()
        for row in rows:
            (root / "vendor_dlkm" / row.split(b"|")[0].decode()).write_text("")
        busybox = root / "bin/busybox"
        busybox.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$PWD/insmod.log"\nexit 0\n')
        busybox.chmod(0o755)
        (root / "slot-mounts.sh").write_text(
            "slot=_b\nmount_firmware(){ return 0; }\nmount_read_only(){ return 0; }\n"
        )
        mock = 'setprop(){ printf "%s=%s\\n" "$1" "$2" >> "$PWD/props.log"; }\n'
        run = sp.run(["bash"], cwd=root, input=mock + script, text=True, timeout=20, capture_output=True)
        assert run.returncode == 0, (run.returncode, run.stderr[-400:])
        log = (root / "tmp/recovery.log").read_text()
        props = (root / "props.log").read_text()
        calls = (root / "insmod.log").read_text().splitlines() if (root / "insmod.log").exists() else []
        assert len(calls) == len(rows) and all(x.startswith("insmod ") for x in calls)
        assert "module pack: ./modules/" + r2 in log
        node.chmod(0o600)  # the service sets mode 222; restore read access for this assertion
        assert "wrote cnss-kiwi fs_ready" in log and node.read_text() == "1\n"
        assert "ctl.start=aera-cellular" in props and "ctl.start=aera-wlan-ready" in props


def prefs():
    script = data("system/bin/aera-mobile-apn-prepare").decode()
    script = script.replace("PATH=/system/bin:/sbin", "PATH=/usr/bin:/bin").replace("/tmp/", "./")
    script = script.replace("/system/bin/aera-mobile-apn", "probe")
    script = re.sub(r"^db=.*$", "db=fixture.db", script, flags=re.M)
    script = re.sub(r"^prefs=.*$", "prefs=fixture.conf", script, flags=re.M)
    assert "/data/" not in script
    mock = """probe(){ printf 'apn0=ctnet\\napn1=3gnet\\napn2=ctnet\\n'; }
setprop(){ printf '%s' "$2" > "$1"; }
getprop(){ cat "$1"; }
"""
    for sub, old, want in [
        (0, "", "ctnet"),
        (1, "", "3gnet"),
        (2, "", "ctnet"),
        (2, "manual", "manual"),
        (1, None, "3gnet"),
    ]:
        with tempfile.TemporaryDirectory() as td:
            prefs_path = Path(td) / "fixture.conf"
            (Path(td) / "fixture.db").touch()
            prefs_path.write_text(
                "ok=yes\nmobile_subscription={}\n".format(sub)
                + ("" if old is None else "mobile_apn={}\n".format(old))
            )
            sp.run(["bash"], cwd=td, input=mock + script, text=True, timeout=5, check=True)
            assert prefs_path.read_text() == "ok=yes\nmobile_subscription={}\nmobile_apn={}\n".format(sub, want)
            assert [
                (Path(td) / "sys.aera.mobile.auto.apn{}".format(i)).read_text() for i in range(3)
            ] == ["ctnet", "3gnet", "ctnet"]


def touch_selector():
    script = data("system/bin/aera-touch-select.sh").decode()
    script = re.sub(r"^PATH=.*$", "PATH=/usr/bin:/bin", script, flags=re.M)
    script = script.replace("/vendor/aera-touch-uwu", "__UWU_SRC__")
    script = script.replace("/odm/", "./odm/").replace("/vendor/", "./vendor/")
    script = script.replace("/proc/sys/kernel/osrelease", "./osrelease")
    script = script.replace("/tmp/recovery.log", "./recovery.log")
    script = script.replace("__UWU_SRC__", "./vendor/aera-touch-uwu")
    stock_paths = [
        "odm/bin/hw/vendor-oplus-hardware-touch-V2-hbp5-service",
        "odm/lib64/vendor.oplus.hardware.touch-V2-ndk.so",
        "odm/lib64/libolc_vnd.so",
        "vendor/lib64/vendor.oplus.hardware.touch-V2-ndk.so",
        "vendor/lib64/libolc_vnd.so",
        "vendor/firmware/tp/ktm/vnd_custom_config_main.xml",
    ]
    uwu_paths = [
        "vendor/aera-touch-uwu/bin/hw/vendor-oplus-hardware-touch-V2-hbp5-service",
        "vendor/aera-touch-uwu/lib64/vendor.oplus.hardware.touch-V2-ndk.so",
        "vendor/aera-touch-uwu/lib64/libolc_vnd.so",
        "vendor/aera-touch-uwu/lib64/libtinyxml2-v34.so",
        "vendor/aera-touch-uwu/firmware/vnd_custom_config_main.xml",
    ]
    for osrel, want_uwu in [
        ("6.6.118-android15-8-ace6-r2-daily-root-4k", False),
        ("6.6.142-android15-8-4k-uwu", True),
    ]:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            for path in stock_paths:
                f = root / path
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("stock:" + path)
            for path in uwu_paths:
                f = root / path
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text("uwu:" + path)
            (root / "osrelease").write_text(osrel + "\n")
            sp.run(["bash"], cwd=root, input=script, text=True, timeout=10, check=True)
            log = (root / "recovery.log").read_text()
            if not want_uwu:
                for path in stock_paths:
                    assert (root / path).read_text().startswith("stock:"), path
                assert "stock stack" in log and "uwu stack" not in log
            else:
                assert (root / "odm/bin/hw/vendor-oplus-hardware-touch-V2-hbp5-service").read_text().startswith("uwu:")
                assert (root / "odm/lib64/vendor.oplus.hardware.touch-V2-ndk.so").read_text().startswith("uwu:")
                assert (root / "odm/lib64/libolc_vnd.so").read_text().startswith("uwu:")
                assert (root / "odm/lib64/libtinyxml2-v34.so").read_text().startswith("uwu:")
                assert (root / "vendor/lib64/libtinyxml2-v34.so").read_text().startswith("uwu:")
                assert (root / "vendor/firmware/tp/ktm/vnd_custom_config_main.xml").read_text().startswith("uwu:")
                assert "uwu stack" in log
    LINES.append("- 触摸自动选择模拟：stock 内核保持原厂栈，uwu 内核复制 uwu Android 37 栈（HAL/V2/libolc/libtinyxml2-v34/配置）；两种内核均通过。")


check("分区大小、文件清单与逐文件 SHA-256", manifest)
check("源码覆盖层与镜像一致", overlay)
check("底包旧触摸已删除，双触摸栈与选择器已安装", removed)
check("自动切卡 APN shim", shim)
for title, names in [
    ("网络", "aera-mobile-apn aera-cellular-provider wpa_cli wpa_supplicant"),
    ("OTA / FastbootD / 7za", "update_engine_sideload aera-otaripper fastbootd 7za"),
    ("ADB / sideload / recovery", "adbd minadbd recovery"),
]:
    check("ELF 结构、执行权限与解释器：" + title, lambda names=names: elf(names))
check("A/B、FBE、动态模块分区配置", partitions)
check("网络脚本、加载清单与运行库", network)
if "--mock" in sys.argv:
    check("镜像 APN 脚本模拟：默认、双卡、手填、字段缺失", prefs)
    check("触摸自动选择脚本模拟：stock/uwu 内核", touch_selector)

LINES += [
    "",
    "## 待实机 / 未覆盖",
    "- 启动与解密、触摸和指纹；Wi-Fi 驱动/关联、蜂窝注册、真实联网、5G、切卡是否重启及运营商显示。",
    "- USB 枚举、MTP、ADB、FastbootD、实际 OTA 写入、备份恢复和刷写均未执行。",
    "- 未运行 LVGL 全界面或 AOSP 专用测试。不要仅凭本报告刷写或擦除。",
]
text = "\n".join(LINES) + "\n"
print(text)
Path("image.md").write_text(text)
if FAILED:
    sys.exit(str(FAILED))
