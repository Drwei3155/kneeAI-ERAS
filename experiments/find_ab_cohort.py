# -*- coding: utf-8 -*-
"""Find the archive cohort that AB06/AB07 belong to, and list its siblings."""
import struct
import urllib.request
from collections import defaultdict

URL = "http://archive.simtk.org/addbiomechanics/addbiomechanics.zip"
UA = "kneeAI-ERAS/1.0"
SIZE = 417665422113


def fr(a, b):
    req = urllib.request.Request(URL, headers={"User-Agent": UA,
                                               "Range": "bytes=%d-%d" % (a, b)})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


tail = fr(SIZE - 65536, SIZE - 1)
loc = tail.rfind(b"PK\x06\x07")
z64 = struct.unpack("<Q", tail[loc + 8:loc + 16])[0]
z = fr(z64, z64 + 55)
(_, _, _, _, _, _, _, n, cds, cdo) = struct.unpack("<IQHHIIQQQQ", z[:56])
cd = fr(cdo, cdo + cds - 1)

names = []
i = 0
while i < len(cd) - 4:
    if cd[i:i + 4] != b"PK\x01\x02":
        i += 1; continue
    fnlen, extralen, clen = struct.unpack("<HHH", cd[i + 28:i + 34])
    names.append(cd[i + 46:i + 46 + fnlen].decode("utf-8", "replace"))
    i += 46 + fnlen + extralen + clen

b3d = [n for n in names if n.lower().endswith(".b3d")]
print("b3d entries: %d" % len(b3d))

print("\n=== 含 AB06 / AB07 的条目 ===")
hits = [n for n in b3d if "AB06" in n.upper() or "AB07" in n.upper()]
for h in hits[:20]:
    print("  ", h)
if not hits:
    print("  （未找到；本地文件名可能已被重命名）")

print("\n=== 按 源/受试者 归组（只列有 _splitN 命名的，与本地格式一致）===")
cohort = defaultdict(set)
for n in b3d:
    parts = n.split("/")
    if len(parts) >= 4:
        src = parts[2] if parts[0] in ("train", "test") else parts[0]
        subj = parts[-2]
        if "_split" in parts[-1]:
            cohort[src].add(subj)
for src in sorted(cohort, key=lambda k: -len(cohort[k])):
    subs = sorted(cohort[src])
    print("  %-46s %3d 受试者" % (src[:46], len(subs)))
    print("      " + ", ".join(subs[:14]) + (" ..." if len(subs) > 14 else ""))
