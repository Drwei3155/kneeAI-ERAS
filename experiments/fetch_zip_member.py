# -*- coding: utf-8 -*-
"""
Fetch ONE .b3d member out of the 418 GB archive using HTTP Range, inflate it,
and parse its header -- proving individual subjects can be obtained without
downloading the archive.
"""
import struct
import urllib.request
import zlib
from pathlib import Path

URL = "http://archive.simtk.org/addbiomechanics/addbiomechanics.zip"
UA = "kneeAI-ERAS/1.0"
SIZE = 417665422113
OUT = Path(r"E:\muscle\ke9.0\_zip_probe")
OUT.mkdir(exist_ok=True)


def fetch_range(start, end):
    req = urllib.request.Request(URL, headers={
        "User-Agent": UA, "Range": "bytes=%d-%d" % (start, end)})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


# ---- central directory (already known to be readable) --------------------
tail = fetch_range(SIZE - 65536, SIZE - 1)
loc = tail.rfind(b"PK\x06\x07")
z64off = struct.unpack("<Q", tail[loc + 8:loc + 16])[0]
z = fetch_range(z64off, z64off + 55)
(sig, recsize, vmb, vne, disk, cd_disk, n_disk, n_total,
 cd_size, cd_off) = struct.unpack("<IQHHIIQQQQ", z[:56])
cd = fetch_range(cd_off, cd_off + cd_size - 1)

entries = []
i = 0
while i < len(cd) - 4:
    if cd[i:i + 4] != b"PK\x01\x02":
        i += 1
        continue
    (sig, vmb, vne, flags, method, mt, md, crc, csize, usize,
     fnlen, extralen, clen, dstart, iattr, eattr, lho) = struct.unpack(
        "<IHHHHHHIIIHHHHHII", cd[i:i + 46])
    name = cd[i + 46:i + 46 + fnlen].decode("utf-8", "replace")
    extra = cd[i + 46 + fnlen:i + 46 + fnlen + extralen]
    if csize == 0xFFFFFFFF or usize == 0xFFFFFFFF or lho == 0xFFFFFFFF:
        j = 0
        while j < len(extra) - 4:
            hid, hl = struct.unpack("<HH", extra[j:j + 4])
            if hid == 0x0001:
                k = j + 4
                if usize == 0xFFFFFFFF:
                    usize = struct.unpack("<Q", extra[k:k + 8])[0]; k += 8
                if csize == 0xFFFFFFFF:
                    csize = struct.unpack("<Q", extra[k:k + 8])[0]; k += 8
                if lho == 0xFFFFFFFF:
                    lho = struct.unpack("<Q", extra[k:k + 8])[0]; k += 8
                break
            j += 4 + hl
    entries.append(dict(name=name, method=method, csize=csize, usize=usize, lho=lho))
    i += 46 + fnlen + extralen + clen

b3d = [e for e in entries if e["name"].lower().endswith(".b3d") and e["csize"] > 1_000_000]
b3d.sort(key=lambda e: e["csize"])
target = b3d[0]
print("smallest b3d member: %s" % target["name"])
print("  method=%d csize=%.2f MB usize=%.2f MB lho=%d"
      % (target["method"], target["csize"] / 1e6, target["usize"] / 1e6, target["lho"]))

# ---- local file header ---------------------------------------------------
lh = fetch_range(target["lho"], target["lho"] + 29)
(sig, ver, flags, method, mt, md, crc, csize, usize, fnlen, extralen) = struct.unpack(
    "<IHHHHHIIIHH", lh[:30])
print("  local header: sig=%r method=%d fnlen=%d extralen=%d"
      % (lh[:4], method, fnlen, extralen))
data_start = target["lho"] + 30 + fnlen + extralen

print("\n  下载中 (%.1f MB) ..." % (target["csize"] / 1e6))
assert target["csize"] > 0, "zero-size member"
raw = fetch_range(data_start, data_start + target["csize"] - 1)
assert len(raw) == target["csize"], "short read: %d != %d" % (len(raw), target["csize"])
print("  收到 %d 字节" % len(raw))
if method == 8:
    data = zlib.decompressobj(-15).decompress(raw)
else:
    data = raw
print("  解压后 %d 字节" % len(data))

name = target["name"].split("/")[-1]
if not name.lower().endswith(".b3d"):
    name += ".b3d"
dest = OUT / name
dest.write_bytes(data)
print("  已写入: %s" % dest)

# ---- parse b3d header with the project's own reader ----------------------
import sys
sys.path.insert(0, r"E:\muscle\ke9.0\kneeAI-ERAS\experiments")
from read_b3d_header import read_header
h = read_header(str(dest))
print("\n  b3d header:")
for attr in ("name", "total_frames", "totalFrames"):
    if hasattr(h, attr):
        print("    %-14s %s" % (attr, getattr(h, attr)))
for attr in ("trials", "dofs", "markers", "processing_passes"):
    if hasattr(h, attr):
        print("    %-14s %d 项" % (attr, len(getattr(h, attr))))
