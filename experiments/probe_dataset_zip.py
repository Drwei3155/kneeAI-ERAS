# -*- coding: utf-8 -*-
"""
Probe whether individual b3d files can be extracted from the 389 GB dataset zip
over HTTP Range requests, without downloading the whole archive.

ZIP layout: [local header + data]* [central directory] [EOCD]
  * The EOCD (or ZIP64 EOCD) sits in the last few KB and gives the central
    directory's offset and size.
  * Each central-directory entry gives the local header offset, the compressed
    size and the compression method, so a single member can be fetched and
    inflated in isolation -- no need for the rest of the archive.
"""
import struct
import sys
import urllib.request

URL = "http://archive.simtk.org/addbiomechanics/addbiomechanics.zip"
UA = "kneeAI-ERAS/1.0"


def head():
    req = urllib.request.Request(URL, method="HEAD", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, dict(r.headers)


def fetch_range(start, end):
    """Inclusive byte range."""
    req = urllib.request.Request(URL, headers={
        "User-Agent": UA, "Range": "bytes=%d-%d" % (start, end)})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.status, r.read()


print("=" * 90)
print("1. HEAD / Range support")
print("=" * 90)
try:
    st, hd = head()
    size = int(hd.get("Content-Length", -1))
    print("  status          :", st)
    print("  Content-Length  : %d bytes (%.1f GB)" % (size, size / 1e9))
    print("  Accept-Ranges   :", hd.get("Accept-Ranges"))
except Exception as exc:
    print("  HEAD failed:", repr(exc))
    size = -1

print()
print("=" * 90)
print("2. Range request works?")
print("=" * 90)
try:
    st, data = fetch_range(0, 3)
    print("  status:", st, " first 4 bytes:", data[:4])
    print("  -> local file header magic PK\\x03\\x04 present:", data[:4] == b"PK\x03\x04")
except Exception as exc:
    print("  range fetch failed:", repr(exc))
    sys.exit(1)

print()
print("=" * 90)
print("3. Locate the End of Central Directory")
print("=" * 90)
try:
    st, tail = fetch_range(size - 65536, size - 1)
    print("  fetched tail:", len(tail), "bytes")
    eocd_pos = tail.rfind(b"PK\x05\x06")
    if eocd_pos >= 0:
        (sig, disk, cd_disk, n_disk, n_total, cd_size, cd_off,
         clen) = struct.unpack("<IHHHHIIH", tail[eocd_pos:eocd_pos + 22])
        print("  EOCD at absolute offset:", size - 65536 + eocd_pos)
        print("  total entries :", n_total)
        print("  CD offset     :", cd_off)
        print("  CD size       :", cd_size)
    else:
        print("  no classic EOCD in last 64 KiB; checking ZIP64 locator")
        loc = tail.rfind(b"PK\x06\x07")
        print("  ZIP64 locator found:", loc >= 0)
        if loc >= 0:
            z64off = struct.unpack("<Q", tail[loc + 8:loc + 16])[0]
            print("  ZIP64 EOCD offset:", z64off)
            st2, z = fetch_range(z64off, z64off + 55)
            (sig, size_rec, vmb, vne, disk, cd_disk, n_disk, n_total,
             cd_size, cd_off) = struct.unpack("<IQHHIIQQQQ", z[:56])
            print("  total entries :", n_total)
            print("  CD offset     :", cd_off)
            print("  CD size       :", cd_size)
except Exception as exc:
    print("  EOCD probe failed:", repr(exc))
