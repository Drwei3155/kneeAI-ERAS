# -*- coding: utf-8 -*-
"""
Cross-check: for every reference that has BOTH a DOI in library.bib and a DOI in
its PubMed record, do the two agree? PubMed's DOI comes from PubmedData, i.e. an
independent registry path from the Crossref lookup used to validate the bib DOI.

Any disagreement is printed and written to data/doi_crosscheck.json. Disagreements
are NOT auto-corrected here - they are reported so the manuscript owner decides.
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


def bib_field(key, field):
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
    fm = re.search(r"(?m)^\s*" + re.escape(field) + r"\s*=\s*\{", body)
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


norm = lambda d: re.sub(r"[^a-z0-9]", "", (d or "").lower())

rows, mismatches, only_bib, only_pm = [], [], [], []
for key in sorted(refs):
    b = bib_field(key, "doi")
    pm = refs[key].get("pmid")
    p = abstracts.get(pm, {}).get("doi") if pm else None
    pmd = refs[key].get("pubmed_doi")
    p = p or pmd
    if b and p:
        ok = norm(b) == norm(p)
        rows.append((key, b, p, ok))
        if not ok:
            mismatches.append((key, b, p))
    elif b and not p:
        only_bib.append((key, b, refs[key].get("pmid")))
    elif p and not b:
        only_pm.append((key, p))

print("=" * 100)
print("DOI cross-check: library.bib  vs  PubMed PubmedData")
print("=" * 100)
print("both present : %d" % len(rows))
print("  agree      : %d" % sum(1 for r in rows if r[3]))
print("  DISAGREE   : %d" % len(mismatches))
print("bib only     : %d" % len(only_bib))
print("PubMed only  : %d" % len(only_pm))

if mismatches:
    print("\n!! DOI DISAGREEMENTS (investigate) !!")
    for key, b, p in mismatches:
        print("   %-32s bib=%-42s pubmed=%s" % (key, b, p))

if only_bib:
    print("\nbib DOI but PubMed returned no DOI field:")
    for key, b, pm in only_bib:
        print("   %-32s %-42s pmid=%s" % (key, b, pm or "—"))

if only_pm:
    print("\nPubMed DOI but no DOI in bib (candidate addition):")
    for key, p in only_pm:
        print("   %-32s %s" % (key, p))

allagree = [k for k, b, p, ok in rows if ok]
print("\nverified-identical DOIs: %d" % len(allagree))
for k in allagree:
    print("   %s" % k)

(DATA / "doi_crosscheck.json").write_text(json.dumps({
    "both_present": [{"key": k, "bib": b, "pubmed": p, "agree": ok} for k, b, p, ok in rows],
    "mismatches": [{"key": k, "bib": b, "pubmed": p} for k, b, p in mismatches],
    "bib_only": [{"key": k, "doi": b, "pmid": pm} for k, b, pm in only_bib],
    "pubmed_only": [{"key": k, "doi": p} for k, p in only_pm],
}, ensure_ascii=False, indent=2), encoding="utf-8")
print("\nwrote", DATA / "doi_crosscheck.json")
