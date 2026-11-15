# -*- coding: utf-8 -*-
"""
Build the complete inventory of the Camargo2021_No_Arm cohort inside the
AddBiomechanics archive, so subjects can be chosen and fetched individually
without downloading the 417.7 GB zip.

Writes: reference_audit/data/camargo2021_noarm_inventory.csv
        manuscript_frontiers/Camargo2021_NoArm_受试者清单.md
"""
import csv
import struct
import urllib.request
from collections import defaultdict
from pathlib import Path

URL = "http://archive.simtk.org/addbiomechanics/addbiomechanics.zip"
UA = "kneeAI-ERAS/1.0"
SIZE = 417665422113
MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
AUD = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit\data")


def fr(a, b):
    req = urllib.request.Request(URL, headers={"User-Agent": UA,
                                               "Range": "bytes=%d-%d" % (a, b)})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


tail = fr(SIZE - 65536, SIZE - 1)
loc = tail.rfind(b"PK\x06\x07")
z64 = struct.unpack("<Q", tail[loc + 8:loc + 16])[0]
z = fr(z64, z64 + 55)
(_, _, _, _, _, _, _, n_total, cds, cdo) = struct.unpack("<IQHHIIQQQQ", z[:56])
cd = fr(cdo, cdo + cds - 1)
print("entries=%d  cd=%d bytes" % (n_total, len(cd)))

rows = []
i = 0
while i < len(cd) - 4:
    if cd[i:i + 4] != b"PK\x01\x02":
        i += 1; continue
    (_, _, _, _, method, _, _, _, csize, usize,
     fnlen, extralen, clen, _, _, _, lho) = struct.unpack("<IHHHHHHIIIHHHHHII", cd[i:i + 46])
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
    if "Camargo2021_Formatted_No_Arm" in name and name.lower().endswith(".b3d"):
        parts = name.split("/")
        subj = parts[-2].split("_split")[0]
        rows.append(dict(member=name, subject=subj, csize=csize,
                         usize=usize, method=method, lho=lho))
    i += 46 + fnlen + extralen + clen

rows.sort(key=lambda r: (r["subject"], r["member"]))
print("Camargo2021_No_Arm b3d 条目: %d" % len(rows))

by_subj = defaultdict(list)
for r in rows:
    by_subj[r["subject"]].append(r)

AUD.mkdir(parents=True, exist_ok=True)
with open(AUD / "camargo2021_noarm_inventory.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["subject", "member", "csize", "usize", "method", "lho"])
    w.writeheader()
    w.writerows(rows)

lines = ["# Camargo2021_No_Arm 受试者清单（AddBiomechanics 归档内）\n",
         "来源：`addbiomechanics.zip`（417.7 GB，`http://archive.simtk.org/addbiomechanics/addbiomechanics.zip`）",
         "路径前缀：`train/No_Arm/Camargo2021_Formatted_No_Arm/`\n",
         "AB06 与 AB07 即出自该组，预处理方式与本稿完全一致。\n",
         "## 总览\n",
         "- 受试者数：**%d**" % len(by_subj),
         "- b3d 文件数：**%d**" % len(rows),
         "- 合计：**%.1f GB**" % (sum(r["csize"] for r in rows) / 1e9),
         "- 本地已有：AB06（split0–4）、AB07（split0–5）\n",
         "## 逐受试者\n",
         "| 受试者 | split 数 | 文件大小 | 本地是否已有 |",
         "|--------|---------|---------|-------------|"]
have = {"AB06", "AB07"}
for s in sorted(by_subj):
    tot = sum(r["csize"] for r in by_subj[s]) / 1e6
    lines.append("| %s | %d | %.0f MB | %s |"
                 % (s, len(by_subj[s]), tot, "✅" if s in have else ""))
lines.append("\n## 每例的 split 明细\n")
for s in sorted(by_subj):
    n = sorted(r["member"].split("/")[-1].replace(".b3d", "") for r in by_subj[s])
    lines.append("- **%s**：%s" % (s, "、".join(n)))
(MF / "Camargo2021_NoArm_受试者清单.md").write_text("\n".join(lines), encoding="utf-8")

print("\n受试者数 %d，文件数 %d，合计 %.1f GB"
      % (len(by_subj), len(rows), sum(r["csize"] for r in rows) / 1e9))
print("%-10s %5s %10s" % ("subject", "splits", "MB"))
for s in sorted(by_subj):
    print("%-10s %5d %10.0f" % (s, len(by_subj[s]),
                                sum(r["csize"] for r in by_subj[s]) / 1e6))
print("\nwrote Camargo2021_NoArm_受试者清单.md")
