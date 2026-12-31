#!/usr/bin/env python3
"""Build the KTM recovery image from the pinned base plus the source overlay."""
import json
import os
import stat
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from image import parse, pack, ramdisk, require, roundtrip, sha  # noqa: E402
import sim_apn_shim  # noqa: E402

MANIFEST = HERE / "image-manifest.json"
AVB = ROOT / "tools/ktm/avbtool.py"
AVB_SHA256 = "e5a664a38db623da00f080219bc0ee60a640a9dc4a872803616fae4938ac749b"
LISTS = ("ramdisk-files.txt", "ramdisk-files.sha256sum")


def avb(out, *args):
    return subprocess.check_output(
        [sys.executable, "-B", str(AVB), *map(str, args)],
        env=dict(os.environ, TMPDIR=str(out)),
        cwd=out,
        text=True,
    )


def save(out, name, text):
    with (out / name).open("x", encoding="utf-8") as f:
        f.write(text)


def build():
    require(__debug__, "do not disable assertions")
    if len(sys.argv) != 3:
        raise SystemExit("usage: build.py BASE_IMAGE OUT_DIR")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    base_path = Path(sys.argv[1])
    out = Path(sys.argv[2]).resolve()
    base = base_path.read_bytes()
    require(sha(base) == manifest["base"]["sha256"], "base image SHA mismatch")
    require(len(base) == manifest["output"]["size"], "base image size mismatch")
    require(sha(AVB.read_bytes()) == AVB_SHA256, "avbtool SHA mismatch")
    for name in (manifest["output"]["file"], "port.json", "SHA256SUMS", "avb-info.txt", "avb-verify.txt"):
        require(not os.path.lexists(out / name), name + " already exists")
    out.mkdir(exist_ok=True)
    img = out / manifest["output"]["file"]

    original = parse(ramdisk(base))
    entries = dict(original)
    next_inode = max(h[0] for h, _ in entries.values()) + 1

    def ensure_dir(path):
        nonlocal next_inode
        if not path or path in (".", "/"):
            return
        if path in entries:
            require(stat.S_ISDIR(entries[path][0][1]), "not a directory: " + path)
            return
        ensure_dir(str(Path(path).parent))
        h = [next_inode, stat.S_IFDIR | 0o755, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(path) + 1, 0]
        entries[path] = (h, b"")
        next_inode += 1

    def put_file(path, data, mode=None):
        nonlocal next_inode
        ensure_dir(str(Path(path).parent))
        if path in entries:
            header = entries[path][0].copy()
            require(stat.S_ISREG(header[1]), "not a regular file: " + path)
        else:
            header = [next_inode, stat.S_IFREG | 0o644, 0, 0, 1, 0, 0, 0, 0, 0, 0, len(path) + 1, 0]
            next_inode += 1
        if mode is not None:
            header[1] = (header[1] & ~0o7777) | mode
        header[6] = len(data)
        header[11] = len(path) + 1
        entries[path] = (header, data)

    components = {}
    for item in manifest["overlay"]:
        src = ROOT / item["source"]
        require(src.is_file(), "missing overlay source: " + item["source"])
        data = src.read_bytes()
        require(data, "empty overlay source: " + item["source"])
        put_file(item["path"], data, int(item["mode"], 8))
        components[item["path"]] = {
            "source": item["source"],
            "sha256": sha(data),
            "size": len(data),
        }

    removed = []
    for path in manifest.get("remove", []):
        require(path in entries, "missing removal target: " + path)
        removed.append({"path": path, "base_sha256": sha(entries[path][1])})
        del entries[path]

    shim = manifest.get("shim")
    if shim:
        main_path = shim["path"]
        require(main_path in entries and stat.S_ISREG(entries[main_path][0][1]), "missing recovery binary")
        require(sha(entries[main_path][1]) == shim["base_sha256"], "unexpected base recovery binary")
        put_file(main_path, sim_apn_shim.patch(entries[main_path][1]))
        components[main_path] = {
            "source": shim["script"], "base_sha256": shim["base_sha256"],
            "sha256": sha(entries[main_path][1]), "kind": "binary shim",
        }

    label = manifest["label"]
    put_file(label["path"], label["text"].encode("utf-8"), 0o644)

    put_file(LISTS[0], ("." + "\n" + "\n".join(sorted(entries)) + "\n").encode("utf-8"), 0o644)
    put_file(
        LISTS[1],
        b"".join(
            (sha(v) + "  ./" + k + "\n").encode("utf-8")
            for k, (h, v) in sorted(entries.items())
            if k != LISTS[1] and stat.S_ISREG(h[1])
        ),
        0o644,
    )

    allowed = {item["path"] for item in manifest["overlay"]}
    allowed.update(manifest.get("remove", []))
    if manifest.get("shim"):
        allowed.add(manifest["shim"]["path"])
    allowed.update({label["path"], *LISTS})
    allowed.update(k for k in entries if k not in original and stat.S_ISDIR(entries[k][0][1]))
    changes = sorted(k for k in entries.keys() | original.keys() if entries.get(k) != original.get(k))
    unexpected = [k for k in changes if k not in allowed]
    require(not unexpected, "unexpected ramdisk changes: " + repr(unexpected))
    raw = pack(entries)
    compressed = roundtrip(raw, 12)
    del raw
    header = bytearray(base[:4096])
    struct.pack_into("<I", header, 12, len(compressed))
    unsigned = bytes(header) + compressed + bytes(-len(compressed) % 4096)
    del compressed
    size = str(manifest["output"]["size"])
    limit = int(avb(out, "add_hash_footer", "--partition_size", size, "--calc_max_image_size"))
    require(len(unsigned) <= limit, "image too large")
    with img.open("xb") as f:
        f.write(unsigned)
    avb(out, "add_hash_footer", "--image", img, "--partition_name", manifest["output"]["partition"],
        "--partition_size", size, "--algorithm", manifest["output"]["avb_algorithm"],
        "--hash_algorithm", "sha256", "--rollback_index", manifest["output"]["avb_rollback_index"],
        "--salt", sha(unsigned)[:32], "--prop",
        "com.android.build.recovery.fingerprint:" + manifest["output"]["fingerprint"])
    save(out, "avb-info.txt", avb(out, "info_image", "--image", img))
    save(out, "avb-verify.txt", avb(out, "verify_image", "--image", img))
    final = img.read_bytes()
    require(len(final) == len(base) and final.startswith(unsigned), "image layout changed")
    require(parse(ramdisk(final)) == entries, "ramdisk verification failed")

    info = {
        "name": manifest["name"],
        "version": manifest["version"],
        "base": manifest["base"]["release"],
        "base_sha256": sha(base),
        "sha256": sha(final),
        "size": len(final),
        "headroom": limit - len(unsigned),
        "ui_source_rebuilt": False,
        "hardware_tested": False,
        "removed": removed,
        "recovery_sha256": sha(entries["system/bin/recovery"][1]),
        "apn_helper_sha256": components["system/bin/aera-mobile-apn"]["sha256"],
        "kernel": manifest["kernel"],
        "components": components,
        "changes": changes,
    }
    save(out, "port.json", json.dumps(info, indent=2, ensure_ascii=False) + "\n")
    save(out, "SHA256SUMS", sha(final) + "  recovery.img\n")
    print(info)


if __name__ == "__main__":
    build()
