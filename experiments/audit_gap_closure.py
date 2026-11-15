# -*- coding: utf-8 -*-
"""
Close the two gaps left by the bidirectional audit:
  A. the 6 sentences that cite >1 reference (numbers could not be attributed)
  B. the references cited with numeric claims that have no local PDF
"""
import json
import re
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
EXP = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments")
REFDIR = EXP / "paper-references"
AUD = EXP / "reference_audit"

BODY = (MF / "main.tex").read_text(encoding="utf-8").split(r"\begin{document}")[-1]
BODY += "\n" + (MF / "supplementary" / "supplementary.tex").read_text(encoding="utf-8")
BODY = re.sub(r"(?m)(?<!\\)%.*$", "", BODY)

CITE = re.compile(r"\\cite[a-z]*\*?(?:\[[^\]]*\])*\{([^}]*)\}")
UNIT = (r"(?:\\?%|\\%|N\$\\cdot\$m|N·m|mm|cm|kg|ms|Hz|\$\^\{?\\circ\}?\$|°|BW|"
        r"N/cm\^?\{?2\}?|s\b(?![a-z]))")
CLAIM_NUM = re.compile(r"(\d+(?:\.\d+)?)\s*(?:~)?\s*" + UNIT)
YEAR = re.compile(r"^(?:19|20)\d{2}$")

# ---- index local PDFs
SOURCES = {}
for p in sorted(REFDIR.glob("*.pdf")):
    c = EXP / "_pdftext" / (p.stem[:120] + ".txt")
    if c.exists():
        SOURCES[p.name] = c.read_text(encoding="utf-8", errors="replace")
    else:
        SOURCES[p.name] = ""

bib = (MF / "references" / "library.bib").read_text(encoding="utf-8")
entries = {}
for m in re.finditer(r"@(\w+)\{\s*([^,]+),", bib):
    key = m.group(2).strip()
    i = m.end(); d = 1
    while i < len(bib) and d:
        if bib[i] == "{": d += 1
        elif bib[i] == "}": d -= 1
        i += 1
    body = bib[m.end():i - 1]
    tm = re.search(r"(?m)^\s*title\s*=\s*\{", body)
    title = ""
    if tm:
        j = tm.end(); d = 1
        while j < len(body) and d:
            if body[j] == "{": d += 1
            elif body[j] == "}": d -= 1
            j += 1
        title = re.sub(r"\s+", " ", body[tm.end():j - 1]).replace("{", "").replace("}", "")
    entries[key] = title


def toks(s):
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return {w for w in s.split() if len(w) > 2}


KEY2TXT = {}
for key, title in entries.items():
    tt = toks(title)
    if not tt: continue
    best, score = None, 0.0
    for fn, txt in SOURCES.items():
        ft = toks(fn)
        if not ft: continue
        s = len(tt & ft) / len(tt | ft)
        if s > score: best, score = fn, s
    if best and score >= 0.30 and SOURCES[best]:
        KEY2TXT[key] = best

sentences = re.split(r"(?<=[.;])\s+", re.sub(r"\s+", " ", BODY))
multi, nopdf = [], []
for s in sentences:
    cites = CITE.findall(s)
    if not cites: continue
    keys = [k.strip() for c in cites for k in c.split(",")]
    vals = [m.group(1) for m in CLAIM_NUM.finditer(s) if not YEAR.match(m.group(1))]
    if not vals: continue
    if len(set(keys)) > 1:
        multi.append((s.strip(), sorted(set(keys)), vals))
    else:
        k = keys[0]
        if k not in KEY2TXT:
            nopdf.append((k, s.strip(), vals, k in entries))

print("=" * 100)
print("A. 多引用句（数值无法自动归属）: %d 条" % len(multi))
print("=" * 100)
for i, (s, keys, vals) in enumerate(multi, 1):
    print("\n[%d] 数值 %s" % (i, "、".join(vals)))
    print("    引用 %s" % "、".join("`%s`" % k for k in keys))
    print("    正文 %s" % s[:260])
    for k in keys:
        have = "有PDF" if k in KEY2TXT else "无PDF"
        print("      - %-32s %s" % (k, have))

print()
print("=" * 100)
print("B. 有数值断言但本地无 PDF 的被引文献: %d 条断言" % len(nopdf))
print("=" * 100)
bykey = {}
for k, s, vals, inbib in nopdf:
    bykey.setdefault(k, []).append((s, vals))
for k in sorted(bykey):
    print("\n`%s`%s" % (k, "" if k in entries else "  (!! 不在 library.bib)"))
    print("   标题: %s" % entries.get(k, "?")[:90])
    for s, vals in bykey[k]:
        print("   声称 %s : %s" % ("、".join(vals), s[:200]))

(AUD / "双向核查_缺口清单.md").write_text(
    "# 双向核查缺口清单\n\n## A. 多引用句（%d 条）\n\n" % len(multi)
    + "\n".join("- **%s** ｜ 引用 %s ｜ 数值 %s\n  > %s"
                % ("、".join(vals), "、".join("`%s`" % k for k in keys),
                   "", s[:260])
                for s, keys, vals in multi).replace("数值 ", "")
    + "\n\n## B. 本地无 PDF 的数值断言（%d 条）\n\n" % len(nopdf)
    + "\n".join("- `%s` 声称 %s\n  > %s" % (k, "、".join(v), s[:240])
                for k, s, v, _ in nopdf),
    encoding="utf-8")
print("\n写入 reference_audit/双向核查_缺口清单.md")
