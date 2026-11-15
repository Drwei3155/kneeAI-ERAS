# -*- coding: utf-8 -*-
"""
Read the ZIP64 central directory over HTTP Range and list the .b3d members,
so individual subjects can be fetched without the full 418 GB archive.
"""
import struct
import urllib.request
from collections import defaultdict

URL = "http://archive.simtk.org/addbiomechanics/addbiomechanics.zip"
UA = "kneeAI-ERAS/1.0"
SIZE = 417665422113


def fetch_range(start, end):
    req = urllib.request.Request(URL, headers={
        "User-Agent": UA, "Range": "bytes=%d-%d" % (start, end)})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


# ---- ZIP64 EOCD ----------------------------------------------------------
tail = fetch_range(SIZE - 65536, SIZE - 1)
loc = tail.rfind(b"PK\x06\x07")
z64off = struct.unpack("<Q", tail[loc + 8:loc + 16])[0]
z = fetch_range(z64off, z64off + 55)
(sig, recsize, vmb, vne, disk, cd_disk, n_disk, n_total,
 cd_size, cd_off) = struct.unpack("<IQHHIIQQQQ", z[:56])
print("ZIP64 EOCD: entries=%d  cd_off=%d  cd_size=%d" % (n_total, cd_off, cd_size))

# ---- central directory ---------------------------------------------------
cd = fetch_range(cd_off, cd_off + cd_size - 1)
print("central directory fetched: %d bytes" % len(cd))

entries = []
i = 0
while i < len(cd) - 4:
    if cd[i:i + 4] != b"PK\x01\x02":
        i += 1
        continue
    (sig, vmb, vne, flags, method, mtime, mdate, crc, csize, usize,
     fnlen, extralen, clen, dstart, iattr, eattr, lho) = struct.unpack(
        "<IHHHHHHIIIHHHHHII", cd[i:i + 46])
    name = cd[i + 46:i + 46 + fnlen].decode("utf-8", "replace")
    extra = cd[i + 46 + fnlen:i + 46 + fnlen + extralen]
    # ZIP64 extended info (0x0001) overrides the 32-bit fields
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

print("parsed entries: %d" % len(entries))

# ---- summarize b3d -------------------------------------------------------
b3d = [e for e in entries if e["name"].lower().endswith(".b3d")]
print()
print("=" * 96)
print("b3d members: %d   total size %.1f GB"
      % (len(b3d), sum(e["csize"] for e in b3d) / 1e9))
print("=" * 96)
methods = defaultdict(int)
for e in b3d:
    methods[e["method"]] += 1
print("compression methods:", dict(methods), "(0=stored, 8=deflate)")

subj = defaultdict(list)
for e in b3d:
    top = e["name"].split("/")[0]
    subj[top].append(e)

print("\n以顶层目录分组的受试者/来源: %d 组" % len(subj))
print("%-28s %4s %10s" % ("group", "n", "GB"))
for g in sorted(subj, key=lambda k: -sum(e["csize"] for e in subj[k]))[:40]:
    tot = sum(e["csize"] for e in subj[g]) / 1e9
    print("%-28s %4d %10.2f" % (g[:28], len(subj[g]), tot))

print("\n--- 前 12 个 b3d 条目（含可直接取用的偏移）---")
for e in b3d[:12]:
    print("  %-62s method=%d  csize=%.1f MB  lho=%d"
          % (e["name"][:62], e["method"], e["csize"] / 1e6, e["lho"]))
