"""Extract individual files out of the split 7z while volumes 003/004 are still
downloading.

Every solid folder is one LZMA2 stream, and the folder's substreams are simply
concatenated in file order, so a file is a byte range in the DECOMPRESSED folder.
This decodes the folder from the start, keeps only the requested ranges, and stops
as soon as the last requested range in that folder has been written.

Only folders whose pack stream lies entirely inside volumes that are readable right
now are attempted; the report from read7z.py decides that.
"""
import json
import lzma
import os
import struct
import sys
import time

REPORT = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\sevenz_report.json"
OUTDIR = r"D:\BaiduNetdiskDownload\Houdini All combined Lightning Setups\工程\_extracted"
PARTS = [
    r"D:\BaiduNetdiskDownload\Houdini All combined Lightning Setups\工程\project.7z.001",
    r"D:\BaiduNetdiskDownload\Houdini All combined Lightning Setups\工程\project.7z.002",
    None,   # 003 still downloading (locked by Baidu Netdisk)
    None,   # 004 still downloading
    r"D:\BaiduNetdiskDownload\Houdini All combined Lightning Setups\工程\project.7z.005",
]
FILLED = {2: 4193255424, 3: 4193255424}

WANTED_SUFFIXES = (".hip",)

with open(REPORT, "r", encoding="utf-8") as fh:
    rep = json.load(fh)

segments = []
total = 0
for idx, path in enumerate(PARTS):
    size = FILLED.get(idx)
    fh = None
    if path and os.path.exists(path):
        fh = open(path, "rb")
        size = os.path.getsize(path)
    if size is None:
        size = 0
    segments.append({"start": total, "size": size, "fh": fh, "idx": idx})
    total += size


def read_at(pos, n):
    out = bytearray()
    while n > 0:
        seg = None
        for s in segments:
            if s["start"] <= pos < s["start"] + s["size"]:
                seg = s
                break
        if seg is None or seg["fh"] is None:
            raise IOError("need a volume we do not have at offset %d" % pos)
        off = pos - seg["start"]
        take = min(n, seg["size"] - off)
        seg["fh"].seek(off)
        chunk = seg["fh"].read(take)
        if not chunk:
            raise IOError("short read at %d" % pos)
        out += chunk
        pos += take
        n -= take
    return bytes(out)


# ---- build per-folder byte ranges from the report's file order
folders = rep["folder_unpack"]
running = {}
ranges = {}          # folder -> list of (offset, size, name)
for f in rep["files"]:
    if f.get("empty") or f.get("folder") is None or not f.get("size"):
        continue
    fid = f["folder"]
    off = running.get(fid, 0)
    running[fid] = off + f["size"]
    ranges.setdefault(fid, []).append((off, f["size"], f["name"]))

targets = []         # (folder, offset, size, outpath)
for fid, lst in ranges.items():
    if not rep["folder_usable"][fid]:
        continue
    for off, size, name in lst:
        if name.lower().endswith(WANTED_SUFFIXES):
            sub = "hammer" if "hammer" in name else ("impact" if "impact" in name else "other")
            out = os.path.join(OUTDIR, sub, os.path.basename(name))
            targets.append((fid, off, size, out, name))

print("TARGETS:")
for t in targets:
    print("  folder=%d off=%,d size=%,d -> %s".replace("%,d", "%d")
          % (t[0], t[1], t[2], t[3]))

by_folder = {}
for t in targets:
    by_folder.setdefault(t[0], []).append(t)

for fid in sorted(by_folder):
    want = sorted(by_folder[fid], key=lambda t: t[1])
    last_end = max(w[1] + w[2] for w in want)
    folder_unpack = folders[fid]
    pack = rep["pack_spans"][fid]
    coder = rep["folder_coders"][fid][0]
    prop = int(coder["props"], 16)
    dict_size = 0xFFFFFFFF if prop == 40 else (2 | (prop & 1)) << (prop // 2 + 11)
    filt = [{"id": lzma.FILTER_LZMA2, "dict_size": dict_size}]

    print("\nFOLDER %d: unpack=%d  packed=%d @ %d  dict=%d  want %d file(s), "
          "stop at output byte %d" % (fid, folder_unpack, pack["size"], pack["start"],
                                      dict_size, len(want), last_end))
    dec = lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=filt)
    pos = pack["start"]
    end = pack["start"] + pack["size"]
    produced = 0
    t0 = time.time()
    handles = {}
    try:
        for _, off, size, out, _name in want:
            os.makedirs(os.path.dirname(out), exist_ok=True)
            handles[off] = [open(out, "wb"), off, size, out, 0]
        while pos < end and produced < last_end and not dec.eof:
            chunk = read_at(pos, min(4 << 20, end - pos))
            pos += len(chunk)
            data = dec.decompress(chunk)
            if not data:
                continue
            out_start = produced
            out_end = produced + len(data)
            for off, h in handles.items():
                if not h[0]:
                    continue
                a = max(off, out_start)
                b = min(off + h[2], out_end)
                if a < b:
                    h[0].write(data[a - out_start:b - out_start])
                    h[4] += b - a
                    if h[4] >= h[2]:
                        h[0].close()
                        print("   WRITTEN %s (%d bytes)" % (h[3], h[2]))
                        h[0] = None
            produced = out_end
            if produced % (256 << 20) < len(data):
                rate = produced / max(time.time() - t0, 1e-6) / 1e6
                print("   %d / %d MiB  (%.0f MiB/s)" % (produced >> 20, folder_unpack >> 20, rate))
    finally:
        for h in handles.values():
            if h[0]:
                h[0].close()
                print("   INCOMPLETE %s  (%d / %d)" % (h[3], h[4], h[2]))
    print("   folder %d done: %d bytes decoded in %.1fs" % (fid, produced, time.time() - t0))

for s in segments:
    if s["fh"] is not None:
        s["fh"].close()
print("\nDONE")
for t in targets:
    ok = os.path.exists(t[3]) and os.path.getsize(t[3]) == t[2]
    print("  %s  %s (%d bytes)" % ("OK  " if ok else "FAIL", t[3],
                                   os.path.getsize(t[3]) if os.path.exists(t[3]) else -1))
