# -*- coding: utf-8 -*-
"""
Verify that the numbers ASSERTED in the human-readable reports
(README.md, 01, 03, 06) actually match data/audit_ledger.json.

This is the check that keeps the deliverable honest: a report can drift away from
its own data after edits, and a reviewer reading only the summary would never see
it. Every asserted figure is recomputed from the ledger and compared as a string.
"""
import json
import re
from collections import Counter
from pathlib import Path

BASE = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit")
DATA = BASE / "data"
TEX = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")

led = json.loads((DATA / "audit_ledger.json").read_text(encoding="utf-8"))
tex = TEX.read_text(encoding="utf-8")

# ---------------------------------------------------------------- recompute truth
ex = Counter(x["existence_tier"] for x in led)
ct = Counter(x["content_tier"] for x in led)
cite_cmds = re.findall(r"\\cite[a-z]*\{([^}]*)\}", tex)
key_refs = [k.strip() for c in cite_cmds for k in c.split(",")]
recs = sum(x["citation_records"] for x in led)

TRUTH = {
    "total_refs": len(led),
    "ex_tested": ex.get("EX_TESTED", 0),
    "ex_alt": ex.get("EX_TESTED_ALT", 0),
    "ex_failed": ex.get("EX_FAILED", 0),
    "c0": ct.get("C0_FULLTEXT_VERBATIM", 0),
    "c1": ct.get("C1_ABSTRACT_VERBATIM", 0),
    "c2": ct.get("C2_ABSTRACT_DIRECTION", 0),
    "c3": ct.get("C3_TITLE_ONLY", 0),
    "c4": ct.get("C4_FULLTEXT_REQUIRED", 0),
    "cite_cmds": len(cite_cmds),
    "key_refs": len(key_refs),
    "records": recs,
    "distinct_keys": len({k.strip() for k in key_refs}),
    "doi_agree": sum(1 for x in led if x["doi_agrees_with_pubmed"]),
    "doi_bib_only": sum(1 for x in led if x["doi_bib_only"]),
    "title_bad": sum(1 for x in led if not x["title_matches"]),
    "author_bad": sum(1 for x in led if x["author_verdict"] not in ("OK", "SOURCE_QUIRK", "n/a")),
    "with_abstract": sum(1 for x in led if x["has_abstract"]),
    "with_pmid": sum(1 for x in led if x["pmid"]),
    "with_doi": sum(1 for x in led if x["doi"]),
}
print("=" * 96)
print("GROUND TRUTH recomputed from data/audit_ledger.json")
print("=" * 96)
for k, v in TRUTH.items():
    print("  %-16s = %s" % (k, v))

# ---------------------------------------------------------------- assertions in reports
# (file, regex whose FIRST group must equal the expected truth key)
CHECKS = [
    ("README.md", r"参考文献总数 \| \*\*(\d+)\*\*", "total_refs"),
    ("README.md", r"有 DOI \| \*\*(\d+) / 50\*\*", "with_doi"),
    ("README.md", r"PubMed 可检索（有 PMID） \| \*\*(\d+) / 50\*\*", "with_pmid"),
    ("README.md", r"已取得 PubMed 摘要 \| \*\*(\d+) / 45\*\*", "with_abstract"),
    ("README.md", r"`EX_TESTED`（DOI 解析 \+ PubMed 命中双通道实测）\*\* \| \*\*(\d+)\*\*", "ex_tested"),
    ("README.md", r"`EX_TESTED_ALT`（专著/预印本，改用替代 registry 实测）\*\* \| \*\*(\d+)\*\*", "ex_alt"),
    ("README.md", r"`EX_FAILED`（已查但未命中）\*\* \| \*\*(\d+)\*\*", "ex_failed"),
    ("README.md", r"DOI 与 PubMed 逐字符一致 \| \*\*(\d+) / \d+（100%）\*\*", "doi_agree"),
    ("README.md", r"`C0` 全文逐字级 \| \*\*(\d+)\*\*", "c0"),
    ("README.md", r"`C1` 摘要逐字级 \| \*\*(\d+)\*\*", "c1"),
    ("README.md", r"`C2` 摘要方向级 \| \*\*(\d+)\*\*", "c2"),
    ("README.md", r"`C3` 仅题录级 \| \*\*(\d+)\*\*", "c3"),
    ("README.md", r"`C4` \*\*需全文核对\*\* \| \*\*(\d+)\*\*", "c4"),
    ("README.md", r"`main\.tex` 中 `\\cite` 命令条数 \| \*\*(\d+)\*\*", "cite_cmds"),
    ("README.md", r"这些命令包含的键引用（key-reference）总数 \| \*\*(\d+)\*\*", "key_refs"),
    ("README.md", r"去重后的（键 × 句子）引用记录数 \| \*\*(\d+)\*\*", "records"),
    ("README.md", r"被引用的不同键 \| \*\*(\d+)\*\*", "distinct_keys"),
    ("03_引用恰当性评估.md", r"`C0` 全文逐字级 \| \*\*(\d+)\*\*", "c0"),
    ("03_引用恰当性评估.md", r"`C1` 摘要逐字级 \| \*\*(\d+)\*\*", "c1"),
    ("03_引用恰当性评估.md", r"`C2` 摘要方向级 \| \*\*(\d+)\*\*", "c2"),
    ("03_引用恰当性评估.md", r"`C3` 仅题录级 \| \*\*(\d+)\*\*", "c3"),
    ("03_引用恰当性评估.md", r"`C4` \*\*需全文核对\*\* \| \*\*(\d+)\*\*", "c4"),
    ("06_逐条核验台账.md", r"DOI 与 PubMed 记录逐字符一致：\*\*(\d+)\*\*", "doi_agree"),
    ("06_逐条核验台账.md", r"标题与 PubMed/Crossref 不一致：\*\*(\d+)\*\*", "title_bad"),
    ("06_逐条核验台账.md", r"作者对账未通过：\*\*(\d+)\*\*", "author_bad"),
    ("06_逐条核验台账.md", r"去重后的 \(键 × 句子\) 引用记录：\*\*(\d+)\*\*", "records"),
    ("06_逐条核验台账.md", r"这些命令包含的键引用（key-reference）总数：\*\*(\d+)\*\*", "key_refs"),
    ("01_参考文献核验总表.md", r"bib 条目总数：\*\*(\d+)\*\*", "total_refs"),
    ("01_参考文献核验总表.md", r"正文引用点总数：\*\*(\d+)\*\*", "records"),
]

print("\n" + "=" * 96)
print("ASSERTION CHECKS  (report text vs recomputed truth)")
print("=" * 96)
bad = 0
for fname, pat, key in CHECKS:
    txt = (BASE / fname).read_text(encoding="utf-8")
    m = re.search(pat, txt)
    if not m:
        print("  [MISS] %-24s %-14s  pattern not found: %s" % (fname, key, pat[:60]))
        bad += 1
        continue
    got = int(m.group(1))
    ok = got == TRUTH[key]
    print("  [%s] %-24s %-14s reported=%-4d truth=%d"
          % ("OK  " if ok else "FAIL", fname, key, got, TRUTH[key]))
    if not ok:
        bad += 1

# 06's own statistic line: EX_TESTED / EX_TESTED_ALT / EX_FAILED
t06 = (BASE / "06_逐条核验台账.md").read_text(encoding="utf-8")
m = re.search(r"已实测确认 = (\d+)；已实测确认（替代registry） = (\d+)；未能确认 = (\d+)", t06)
if m:
    vals = tuple(int(x) for x in m.groups())
    want = (TRUTH["ex_tested"], TRUTH["ex_alt"], TRUTH["ex_failed"])
    ok = vals == want
    print("  [%s] %-24s %-14s reported=%s truth=%s"
          % ("OK  " if ok else "FAIL", "06_逐条核验台账.md", "existence trio", vals, want))
    if not ok:
        bad += 1
else:
    print("  [MISS] 06_逐条核验台账.md  existence-trio line not found")
    bad += 1

m = re.search(r"全文逐字级 = (\d+)；摘要逐字级 = (\d+)；摘要方向级 = (\d+)；仅题录级（无摘要） = (\d+)；需全文核对 = (\d+)", t06)
if m:
    vals = tuple(int(x) for x in m.groups())
    want = (TRUTH["c0"], TRUTH["c1"], TRUTH["c2"], TRUTH["c3"], TRUTH["c4"])
    ok = vals == want
    print("  [%s] %-24s %-14s reported=%s truth=%s"
          % ("OK  " if ok else "FAIL", "06_逐条核验台账.md", "content tiers", vals, want))
    if not ok:
        bad += 1
else:
    print("  [MISS] 06_逐条核验台账.md  content-tier line not found")
    bad += 1

print("\n" + "=" * 96)
print("RESULT: %d assertion(s) failed" % bad)
print("=" * 96)
raise SystemExit(1 if bad else 0)
