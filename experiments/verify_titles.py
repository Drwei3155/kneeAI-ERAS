# -*- coding: utf-8 -*-
"""
Systematic title agreement check.

For every reference, compare the title written in library.bib against the title
independently reported by (a) PubMed and (b) Crossref. This is the check that
catches a citation pointing at the WRONG PAPER, which DOI resolution alone
cannot detect (a DOI can resolve while the title text describes something else).

Similarity = token-set Jaccard on normalised words, with a containment variant so
that subtitle truncation is not reported as a mismatch.
"""
import json
import re
from pathlib import Path

BASE = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit")
DATA = BASE / "data"
BIB = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\references\library.bib")

refs = json.loads((DATA / "refs_final.json").read_text(encoding="utf-8"))
abstracts = json.loads((DATA / "pubmed_abstracts.json").read_text(encoding="utf-8"))
bib_text = BIB.read_text(encoding="utf-8")

STOP = {"a", "an", "the", "of", "in", "on", "for", "and", "to", "with", "by", "from",
        "during", "using", "at", "as", "is", "are", "between", "after", "before"}


def bib_title(key):
    m = re.search(r"@\w+\{\s*" + re.escape(key) + r"\s*,", bib_text)
    if not m:
        return None
    i = m.end()
    depth = 1
    while i < len(bib_text) and depth:
        if bib_text[i] == "{":
            depth += 1
        elif bib_text[i] == "}":
            depth -= 1
        i += 1
    body = bib_text[m.end():i - 1]
    fm = re.search(r"(?m)^\s*title\s*=\s*\{", body)
    if not fm:
        return None
    j = fm.end()
    depth = 1
    while j < len(body) and depth:
        if body[j] == "{":
            depth += 1
        elif body[j] == "}":
            depth -= 1
        j += 1
    return " ".join(body[fm.end():j - 1].split())


def toks(s):
    s = re.sub(r"\\[a-zA-Z]+", " ", s or "")
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return {w for w in s.split() if w and w not in STOP and len(w) > 1}


def sim(a, b):
    A, B = toks(a), toks(b)
    if not A or not B:
        return None
    j = len(A & B) / len(A | B)
    cont = len(A & B) / min(len(A), len(B))
    return max(j, cont)


rows = []
for key in sorted(refs):
    bt = bib_title(key)
    pm = refs[key].get("pmid")
    pt = abstracts.get(pm, {}).get("title") if pm else None
    ct = refs[key].get("crossref_title")
    s_pm, s_cr = sim(bt, pt), sim(bt, ct)
    rows.append((key, s_pm, s_cr, bt, pt, ct))

print("=" * 110)
print("TITLE AGREEMENT  (bib title vs PubMed title / vs Crossref title)")
print("=" * 110)
print("%-32s %6s %6s" % ("key", "vsPMID", "vsCR"))
flagged = []
for key, s_pm, s_cr, bt, pt, ct in rows:
    def f(x):
        return "  --  " if x is None else "%6.2f" % x
    worst = min([x for x in (s_pm, s_cr) if x is not None], default=None)
    mark = ""
    if worst is not None and worst < 0.75:
        mark = "   <<< CHECK"
        flagged.append((key, worst, bt, pt, ct))
    print("%-32s %s %s%s" % (key, f(s_pm), f(s_cr), mark))

print("\nflagged: %d" % len(flagged))
for key, worst, bt, pt, ct in flagged:
    print("\n" + "-" * 100)
    print("%s  (worst similarity %.2f)" % (key, worst))
    print("  bib      : %s" % bt)
    print("  pubmed   : %s" % (pt if pt else "—"))
    print("  crossref : %s" % (ct if ct else "—"))

(DATA / "title_agreement.json").write_text(json.dumps(
    [{"key": k, "sim_pubmed": a, "sim_crossref": b, "bib": x, "pubmed": y, "crossref": z}
     for k, a, b, x, y, z in rows], ensure_ascii=False, indent=2), encoding="utf-8")
print("\nwrote", DATA / "title_agreement.json")
