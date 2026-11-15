# -*- coding: utf-8 -*-
"""
Submission-quality audit for things the automated suite does NOT cover:

 1. Is every supplementary section (S1..S9) actually referenced from the main text?
 2. Is the naming consistent ("Supplementary Note" vs "Supplementary Section")?
 3. Do S-number cross-references inside the main text point at sections that exist?
 4. Does the cover letter assert anything stronger than the manuscript does?
"""
import re
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
main = (MF / "main.tex").read_text(encoding="utf-8")
sup = (MF / "supplementary" / "supplementary.tex").read_text(encoding="utf-8")
cov = (MF / "cover_letter.tex").read_text(encoding="utf-8")

print("=" * 100)
print("1. 补充材料小节 vs 正文引用")
print("=" * 100)
defined = re.findall(r"\\section\*\{S(\d+)\.", sup)
defined = sorted({int(d) for d in defined})
print("  补充材料定义的小节: %s" % ", ".join("S%d" % d for d in defined))

refs = re.findall(r"Supplementary (?:Note|Section|Material)?\s*~?\s*S(\d+)", main)
refs_int = [int(r) for r in refs]
print("  正文引用的 S 编号  : %s" % (sorted(set(refs_int)) or "无"))

unref = [d for d in defined if d not in refs_int]
missing = [r for r in sorted(set(refs_int)) if r not in defined]
print()
if unref:
    print("  [WARN] 定义了但正文从未引用: %s" % ", ".join("S%d" % u for u in unref))
else:
    print("  [ OK ] 每个补充小节都被正文引用")
if missing:
    print("  [FAIL] 正文引用了不存在的: %s" % ", ".join("S%d" % m for m in missing))
else:
    print("  [ OK ] 正文引用的 S 编号都存在")

print()
print("=" * 100)
print("2. 命名一致性")
print("=" * 100)
for pat in [r"Supplementary Note", r"Supplementary Section", r"Supplementary Material",
            r"supplementary (?:note|section|material)"]:
    n = len(re.findall(pat, main))
    print("  %-28s %d 次" % (pat.replace("\\", ""), n))
# 具体出现位置
for m in re.finditer(r"Supplementary (?:Note|Section|Material)\s*~?\s*S?\d*", main):
    ctx = " ".join(main[max(0, m.start() - 60):m.end() + 50].split())
    print("    - %s" % ctx[:150])

print()
print("=" * 100)
print("3. 正文里对补充材料的引用是否都带 S 编号")
print("=" * 100)
bare = [m for m in re.finditer(r"Supplementary (?:Note|Section|Material)(?!\s*~?\s*S\d)", main)]
if bare:
    for m in bare:
        ctx = " ".join(main[max(0, m.start() - 70):m.end() + 60].split())
        print("  [WARN] 未带编号: %s" % ctx[:170])
else:
    print("  [ OK ] 全部带 S 编号")

print()
print("=" * 100)
print("4. Cover letter 的关键断言 vs 正文措辞")
print("=" * 100)
claims = [
    ("GRF 因果",  r"identifies subject-specific load calibration, not a larger", "cover"),
    ("GRF 因果",  r"remains a hypothesis", "main"),
    ("GRF 因果",  r"not a demonstrated cause", "main"),
    ("acausal",   r"invariant to", "cover"),
    ("first-claim", r"to our knowledge", "main"),
]
for label, pat, where in claims:
    src = {"cover": cov, "main": main}[where]
    n = len(re.findall(pat, src, re.I))
    print("  %-12s %-46s in %-5s : %d" % (label, pat[:44], where, n))
