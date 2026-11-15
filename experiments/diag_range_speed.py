# -*- coding: utf-8 -*-
"""Diagnose why the 45 MB range fetch stalls: time to first byte, throughput."""
import struct
import time
import urllib.request

URL = "http://archive.simtk.org/addbiomechanics/addbiomechanics.zip"
UA = "kneeAI-ERAS/1.0"
SIZE = 417665422113


def fr(a, b, timeout=60):
    req = urllib.request.Request(URL, headers={"User-Agent": UA,
                                               "Range": "bytes=%d-%d" % (a, b)})
    return urllib.request.urlopen(req, timeout=timeout)


# locate AB20_split0 via the cached inventory
import csv
from pathlib import Path
inv = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit\data\camargo2021_noarm_inventory.csv")
row = None
with open(inv, encoding="utf-8") as fh:
    for r in csv.DictReader(fh):
        if r["member"].endswith("AB20_split0.b3d"):
            row = r
            break
print("target:", row["member"])
csize = int(row["csize"]); usize = int(row["usize"]); lho = int(row["lho"])
print("  csize=%.1f MB  usize=%.1f MB  lho=%d" % (csize / 1e6, usize / 1e6, lho))

# local header
lh = fr(lho, lho + 29).read()
(_, _, _, method, _, _, _, _, _, fnlen, extralen) = struct.unpack("<IHHHHHIIIHH", lh[:30])
ds = lho + 30 + fnlen + extralen
print("  method=%d  data_start=%d" % (method, ds))

# time to first byte, small probe
print("\n-- probe: first 64 KB --")
t0 = time.time()
with fr(ds, ds + 65535) as r:
    print("  headers after %.2fs  status=%s  content-length=%s"
          % (time.time() - t0, r.status, r.headers.get("Content-Length")))
    b = r.read(65536)
    print("  got %d bytes at %.2fs" % (len(b), time.time() - t0))

# time a 4 MB chunk
print("\n-- probe: 4 MB --")
t0 = time.time()
with fr(ds, ds + 4 * 1024 * 1024 - 1) as r:
    total = 0
    while True:
        buf = r.read(1024 * 1024)
        if not buf:
            break
        total += len(buf)
        print("    %6.1f MB  %.2fs" % (total / 1e6, time.time() - t0), flush=True)
print("  4 MB in %.2fs" % (time.time() - t0))

# time the FULL range in one request
print("\n-- probe: full %0.1f MB range, chunked read --" % (csize / 1e6))
t0 = time.time()
with fr(ds, ds + csize - 1, timeout=600) as r:
    total = 0
    last = t0
    while True:
        buf = r.read(4 * 1024 * 1024)
        if not buf:
            break
        total += len(buf)
        now = time.time()
        if now - last > 3:
            print("    %6.1f / %.1f MB  %.1fs  (%.1f MB/s)"
                  % (total / 1e6, csize / 1e6, now - t0, total / 1e6 / (now - t0)), flush=True)
            last = now
print("  TOTAL %d bytes in %.1fs (%.2f MB/s)"
      % (total, time.time() - t0, total / 1e6 / (time.time() - t0)))
