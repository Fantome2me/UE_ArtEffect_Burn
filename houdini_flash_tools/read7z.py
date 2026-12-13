"""Read a split 7z archive's header without needing every volume.

The 7z file table sits at the END of the stream, so with only the last volume plus
the first one it can still be decoded - which is what this does: it presents the
volume set as one virtual seekable stream and fills the volumes that are still
downloading (and locked by Baidu Netdisk) with zeros, since the header does not
live in them.

Writes a JSON report: every file with its size, plus where each pack stream sits.
"""
import json
import lzma
import os
import struct
import sys
import traceback

PARTS = [
    (r"D:\BaiduNetdiskDownload\Houdini All combined Lightning Setups\工程\project.7z.001", None),
    (r"D:\BaiduNetdiskDownload\Houdini All combined Lightning Setups\工程\project.7z.002", None),
    (r"D:\BaiduNetdiskDownload\Houdini All combined Lightning Setups\工程\project.7z.003.baiduyun.p.downloading", 4193255424),
    (r"D:\BaiduNetdiskDownload\Houdini All combined Lightning Setups\工程\project.7z.004.baiduyun.p.downloading", 4193255424),
    (r"D:\BaiduNetdiskDownload\Houdini All combined Lightning Setups\工程\project.7z.005", None),
]
OUT = r"E:\UE_ArtEffect_Burn\houdini_flash_tools\sevenz_report.json"

segments = []
total = 0
for path, forced in PARTS:
    size = forced
    fh = None
    if size is None:
        try:
            fh = open(path, "rb")
            size = os.path.getsize(path)
        except OSError as exc:
            fh = None
            size = forced or 0
            print("NOTE cannot open %s (%s) - treated as zeros" % (os.path.basename(path), exc))
    segments.append({"name": os.path.basename(path), "start": total, "size": size, "fh": fh})
    total += size
print("VIRTUAL SIZE %d  (%.2f GiB)" % (total, total / (1024.0 ** 3)))


def read_at(pos, n):
    out = bytearray()
    if pos < 0:
        return bytes(out)
    while n > 0:
        seg = None
        for s in segments:
            if s["start"] <= pos < s["start"] + s["size"]:
                seg = s
                break
        if seg is None:
            break
        off = pos - seg["start"]
        take = min(n, seg["size"] - off)
        if seg["fh"] is None:
            out += b"\x00" * take
        else:
            seg["fh"].seek(off)
            out += seg["fh"].read(take)
        pos += take
        n -= take
    return bytes(out)


class BR(object):
    def __init__(self, buf):
        self.b = buf
        self.i = 0

    def u8(self):
        v = self.b[self.i]
        self.i += 1
        return v

    def take(self, n):
        v = self.b[self.i:self.i + n]
        self.i += n
        return v

    def num(self):
        first = self.u8()
        mask = 0x80
        value = 0
        for k in range(8):
            if (first & mask) == 0:
                value += (first & (mask - 1)) << (8 * k)
                return value
            value |= self.u8() << (8 * k)
            mask >>= 1
        return value

    def u32(self):
        return struct.unpack("<I", self.take(4))[0]

    def u64(self):
        return struct.unpack("<Q", self.take(8))[0]


def read_bits(br, n):
    out = []
    mask = 0
    cur = 0
    for _ in range(n):
        if mask == 0:
            cur = br.u8()
            mask = 0x80
        out.append(1 if (cur & mask) else 0)
        mask >>= 1
    return out


def parse_folder(br):
    ncoders = br.num()
    coders = []
    for _ in range(ncoders):
        flags = br.u8()
        idsize = flags & 0x0F
        cid = br.take(idsize)
        if flags & 0x10:
            nin = br.num()
            nout = br.num()
        else:
            nin = nout = 1
        if flags & 0x20:
            psize = br.num()
            props = br.take(psize)
        else:
            props = b""
        coders.append({"cid": cid, "props": props, "nin": nin, "nout": nout,
                       "unpack": None})
    total_out = sum(c["nout"] for c in coders)
    total_in = sum(c["nin"] for c in coders)
    for _ in range(total_out - 1):
        br.num()
        br.num()
    if total_in != 1:
        npacked = total_in - (total_out - 1)
        for _ in range(npacked):
            br.num()
    return {"coders": coders}


def skip_crc(br, n_items):
    """kCRC: one 'all defined' byte, then either n_items dwords or a bit vector +
    that many dwords.  Reading `defined` dwords instead of n_items desyncs the
    parser on the very next tag."""
    defined = br.u8()
    if defined == 0:
        m = br.num()
        flags = read_bits(br, m)
        for f in flags:
            if f:
                br.take(4)
    else:
        for _ in range(n_items):
            br.take(4)


def parse_streams_info(br):
    info = {"pack_pos": 0, "pack_sizes": [], "folders": [], "substreams": None}
    while True:
        t = br.u8()
        if t == 0x00:
            break
        if t == 0x06:                                    # kPackInfo
            info["pack_pos"] = br.num()
            n = br.num()
            while True:
                t2 = br.u8()
                if t2 == 0x00:
                    break
                if t2 == 0x09:
                    info["pack_sizes"] = [br.num() for _ in range(n)]
                elif t2 == 0x0A:
                    skip_crc(br, n)
                else:
                    raise ValueError("packinfo %02x" % t2)
        elif t == 0x07:                                  # kUnPackInfo
            t2 = br.u8()
            if t2 != 0x0B:
                raise ValueError("expected kFolder, got %02x" % t2)
            nf = br.num()
            ext = br.u8()
            if ext != 0:
                raise ValueError("external folders unsupported")
            folders = [parse_folder(br) for _ in range(nf)]
            t3 = br.u8()
            if t3 != 0x0C:
                raise ValueError("expected kCodersUnPackSize, got %02x" % t3)
            for f in folders:
                for c in f["coders"]:
                    c["unpack"] = br.num()
            t4 = br.u8()
            if t4 == 0x0A:
                skip_crc(br, nf)
                t4 = br.u8()
            if t4 != 0x00:
                raise ValueError("unpackinfo tail %02x" % t4)
            info["folders"] = folders
        elif t == 0x08:                                  # kSubStreamsInfo
            subs = []
            sizes_flat = []
            while True:
                t2 = br.u8()
                if t2 == 0x00:
                    break
                if t2 == 0x0D:                           # kNumUnPackStream
                    subs = [br.num() for _ in range(len(info["folders"]))]
                elif t2 == 0x09:                         # kSize
                    # one size for every substream except the LAST one in each
                    # folder; the last is derived from the folder's unpack size
                    cnt = (sum(subs) - len(info["folders"])) if subs else 0
                    sizes_flat = [br.num() for _ in range(max(cnt, 0))]
                elif t2 == 0x0A:
                    skip_crc(br, sum(subs) if subs else 1)
                else:
                    raise ValueError("substreams %02x" % t2)
            info["substreams"] = subs
            info["sizes_flat"] = sizes_flat
        else:
            raise ValueError("streamsinfo %02x" % t)
    return info


def parse_files_info(br):
    nfiles = br.num()
    files = [{"name": None, "size": None, "empty": False} for _ in range(nfiles)]
    while True:
        t = br.u8()
        if t == 0x00:
            break
        size = br.num()
        end = br.i + size
        if t == 0x0E:                                    # kEmptyStream
            for i, b in enumerate(read_bits(br, nfiles)):
                if b:
                    files[i]["empty"] = True
        elif t == 0x11:                                  # kName
            ext = br.u8()
            raw = br.take(end - br.i)
            names = raw.decode("utf-16-le", "replace").split("\x00")
            for i in range(nfiles):
                files[i]["name"] = names[i] if i < len(names) else None
        elif t == 0x09:                                  # kSize
            for f in files:
                if not f["empty"]:
                    f["size"] = br.num()
        br.i = end
    return files


def decode_folder(folder, packed):
    c = folder["coders"][0]
    if c["cid"] == b"\x00":
        return packed[:c["unpack"]]
    if c["cid"] == b"\x21" or c["cid"] == b"\x03\x01\x01":
        if c["cid"] == b"\x21":
            prop = c["props"][0]
            if prop > 40:
                raise ValueError("bad lzma2 prop")
            dict_size = 0xFFFFFFFF if prop == 40 else (2 | (prop & 1)) << (prop // 2 + 11)
            filt = [{"id": lzma.FILTER_LZMA2, "dict_size": dict_size}]
        else:
            p = c["props"]
            b0 = p[0]
            if b0 >= 9 * 5 * 5:
                raise ValueError("bad lzma1 props")
            lc = b0 % 9
            rest = b0 // 9
            lp = rest % 5
            pb = rest // 5
            dict_size = struct.unpack("<I", p[1:5])[0]
            filt = [{"id": lzma.FILTER_LZMA1, "dict_size": dict_size,
                     "lc": lc, "lp": lp, "pb": pb}]
        d = lzma.LZMADecompressor(format=lzma.FORMAT_RAW, filters=filt)
        return d.decompress(packed, max_length=c["unpack"])[:c["unpack"]]
    raise ValueError("unsupported coder %s" % c["cid"].hex())


report = {"errors": []}
try:
    sig = read_at(0, 32)
    if sig[:6] != b"7z\xbc\xaf\x27\x1c":
        raise ValueError("not a 7z signature: " + sig[:8].hex())
    ver = sig[6:8]
    nh_off, nh_size, nh_crc = struct.unpack("<QQI", sig[12:32])
    report["signature_ok"] = True
    report["version"] = list(ver)
    report["next_header_offset"] = nh_off
    report["next_header_size"] = nh_size
    report["stream_data_end"] = 32 + nh_off

    nh = read_at(32 + nh_off, nh_size)
    report["next_header_first_byte"] = nh[0] if nh else None
    br = BR(nh)
    kind = br.u8()
    if kind == 0x17:                                     # kEncodedHeader
        enc = parse_streams_info(br)
        report["header_encoded"] = True
        packs = enc["pack_sizes"]
        need = sum(packs)
        blob = read_at(32 + enc["pack_pos"], need)
        report["header_pack_bytes"] = need
        hdr = b""
        off = 0
        for folder, psize in zip(enc["folders"], packs):
            hdr += decode_folder(folder, blob[off:off + psize])
            off += psize
        report["header_decoded_bytes"] = len(hdr)
        br = BR(hdr)
        kind = br.u8()
    else:
        report["header_encoded"] = False

    if kind != 0x01:
        raise ValueError("unexpected main header tag %02x" % kind)

    main = None
    files = []
    while True:
        t = br.u8()
        if t == 0x00:
            break
        if t == 0x04:                                    # kMainStreamsInfo
            main = parse_streams_info(br)
        elif t == 0x05:                                  # kFilesInfo
            files = parse_files_info(br)
        elif t == 0x03:                                  # kArchiveProperties
            raise ValueError("archive properties unsupported")
        else:
            raise ValueError("main header tag %02x" % t)

    report["pack_pos"] = (main or {}).get("pack_pos", 0)
    report["pack_sizes"] = (main or {}).get("pack_sizes", [])
    report["folders"] = len((main or {}).get("folders", []))
    c0 = None
    if main and main["folders"]:
        c0 = [{"cid": c["cid"].hex(), "props": c["props"].hex(),
               "unpack": c["unpack"]} for c in main["folders"][0]["coders"]]
    report["first_folder"] = c0

    # where each pack stream physically sits, so it is obvious which volume a file
    # needs and whether that volume is one we actually have
    base = 32 + report["pack_pos"]
    pos = base
    spans = []
    for i, ps in enumerate(report["pack_sizes"]):
        which = []
        for s in segments:
            lo, hi = s["start"], s["start"] + s["size"]
            if pos < hi and pos + ps > lo:
                which.append((s["name"], s["fh"] is not None))
        spans.append({"pack": i, "start": pos, "size": ps, "segments": which})
        pos += ps
    report["pack_spans"] = spans[:12]
    report["pack_count"] = len(report["pack_sizes"])
    report["pack_total"] = sum(report["pack_sizes"])

    report["files"] = [{"name": f["name"], "size": f["size"], "empty": f["empty"]}
                       for f in files]
    report["file_count"] = len(files)

    # ---- map every file to its solid folder, so it is clear what can be pulled out
    #      with the volumes that are actually on disk right now
    folders = (main or {}).get("folders", [])
    counts = (main or {}).get("substreams") or [1] * len(folders)
    sizes_flat = (main or {}).get("sizes_flat") or []
    si = 0
    subs_per_folder = []
    for i, cnt in enumerate(counts):
        unpack = folders[i]["coders"][0]["unpack"]
        known = sizes_flat[si:si + max(cnt - 1, 0)]
        si += max(cnt - 1, 0)
        last = unpack - sum(known)
        subs_per_folder.append(list(known) + [max(last, 0)])

    usable_folder = []
    for i in range(len(folders)):
        segs = spans[i]["segments"] if i < len(spans) else []
        usable_folder.append(bool(segs) and all(ok for _, ok in segs))

    queue = []
    for i, lst in enumerate(subs_per_folder):
        for s in lst:
            queue.append((i, s))

    qi = 0
    for f in files:
        if f["empty"]:
            continue
        if qi < len(queue):
            f["folder"], f["size"] = queue[qi]
            f["usable"] = usable_folder[f["folder"]]
            qi += 1

    report["folder_coders"] = [[{"cid": c["cid"].hex(), "props": c["props"].hex(),
                                "unpack": c["unpack"]} for c in f["coders"]]
                               for f in folders]
    report["folder_usable"] = usable_folder
    report["folder_unpack"] = [folders[i]["coders"][0]["unpack"] for i in range(len(folders))]
    report["substreams_per_folder"] = counts
    report["files"] = [{"name": f.get("name"), "size": f.get("size"),
                        "folder": f.get("folder"), "usable": f.get("usable"),
                        "empty": f["empty"]} for f in files]
    report["hips"] = [{"name": f["name"], "size": f["size"], "folder": f["folder"],
                       "usable": f.get("usable")}
                      for f in files if f.get("name") and f["name"].lower().endswith(".hip")]
except Exception:
    report["errors"].append(traceback.format_exc())

for s in segments:
    if s["fh"] is not None:
        s["fh"].close()

text = json.dumps(report, ensure_ascii=False, indent=1, default=str)
with open(OUT, "w", encoding="utf-8") as fh:
    fh.write(text)
print("SEVENZ " + text[:4000])
