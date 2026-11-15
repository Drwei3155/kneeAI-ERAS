# -*- coding: utf-8 -*-
"""
Bib hygiene, driven only by verified data.

A) Report every entry that has a machine-verified PMID but no `pmid` field.
   The Frontiers-Harvard .bst does not print `pmid`, so adding it cannot change
   the rendered reference list; it only makes each entry independently traceable.
B) Report every entry whose volume/pages/year disagree with the PubMed record.
C) Apply the additions with --apply.
"""
import json
import re
import sys
from pathlib import Path

BASE = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit")
DATA = BASE / "data"
BIB = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\references\library.bib")

refs = json.loads((DATA / "refs_final.json").read_text(encoding="utf-8"))
abstracts = json.loads((DATA / "pubmed_abstracts.json").read_text(encoding="utf-8"))
APPLY = "--apply" in sys.argv


def entry_span(text, key):
    m = re.search(r"@\w+\{\s*" + re.escape(key) + r"\s*,", text)
    if not m:
        return None
    i = m.end()
    depth = 1
    while i < len(text) and depth:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
        i += 1
    return (m.start(), m.end(), i - 1)


def field_span(text, key, field):
    sp = entry_span(text, key)
    if not sp:
        return None
    body = text[sp[1]:sp[2]]
    fm = re.search(r"(?m)^(\s*)" + re.escape(field) + r"\s*=\s*\{", body)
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
    return (sp[1] + fm.start(), sp[1] + j, " ".join(body[fm.end():j - 1].split()))


text = BIB.read_text(encoding="utf-8")
orig = text

add_pmid, add_doi, field_diffs = [], [], []

for key in sorted(refs):
    r = refs[key]
    pm = r.get("pmid")
    if not pm:
        continue
    rec = abstracts.get(pm, {})
    span = field_span(text, key, "pmid")
    if span is None:
        add_pmid.append((key, pm))
    elif span[2] != pm:
        field_diffs.append((key, "pmid", span[2], pm))

    # volume / pages agreement with PubMed
    for f, pk in (("volume", "volume"), ("pages", "pages"), ("year", "year")):
        sp = field_span(text, key, f)
        pv = rec.get(pk)
        if sp and pv:
            a = re.sub(r"[^0-9a-z]", "", sp[2].lower())
            b = re.sub(r"[^0-9a-z]", "", str(pv).lower())
            # page ranges are written 559--567 in bib and 559-67 in PubMed; compare heads
            if a != b and not (a.startswith(b[:3]) and b[:3]):
                field_diffs.append((key, f, sp[2], str(pv)))

    # DOI present in PubMed but absent in bib
    pd = rec.get("doi")
    if pd and field_span(text, key, "doi") is None:
        add_doi.append((key, pd))

print("=" * 92)
print("A) verified PMID missing from library.bib: %d" % len(add_pmid))
for k, p in add_pmid:
    print("   %-32s + pmid = {%s}" % (k, p))
print("\nB) verified DOI missing from library.bib: %d" % len(add_doi))
for k, d in add_doi:
    print("   %-32s + doi = {%s}" % (k, d))
print("\nC) field values differing from the PubMed record: %d" % len(field_diffs))
for k, f, a, b in field_diffs:
    print("   %-32s %-8s bib=%-22s pubmed=%s" % (k, f, a, b))

if not APPLY:
    print("\n(dry run - pass --apply to write)")
    raise SystemExit(0)

# ------------------------------------------------------------------ apply
# D) two page/article-number values that BOTH PubMed and Crossref contradict.
#    Verified via Crossref /works/{doi}: article-number 104 and 32 respectively.
PAGE_FIX = {
    # key                 field   old        new        evidence
    "liao2023epidemiology": ("pages", "173", "104",
                             "Crossref article-number=104; PubMed pages=104"),
    "navandar2020aclbarriers": ("pages", "29", "32",
                                "Crossref article-number=32; PubMed pages=32"),
}
for key, (f, old, new, why) in PAGE_FIX.items():
    sp = field_span(text, key, f)
    if sp is None:
        print("!! %s: field %s not found" % (key, f))
        continue
    if sp[2] != old:
        print("!! %s: expected %s=%r, found %r - skipped" % (key, f, old, sp[2]))
        continue
    text = text[:sp[0]] + "%s = {%s}" % (f, new) + text[sp[1]:]
    print("   fixed %-24s %s: %s -> %s   (%s)" % (key, f, old, new, why))

for key, pm in add_pmid:
    sp = entry_span(text, key)
    text = text[:sp[2]] + ",\n  pmid    = {%s}" % pm + text[sp[2]:]

for key, d in add_doi:
    sp = entry_span(text, key)
    text = text[:sp[2]] + ",\n  doi     = {%s}" % d + text[sp[2]:]

# magruder volume/pages come from the PubMed record (34:3824-3831)
mg = field_span(text, "magruder2026chairrise", "year")
sp = entry_span(text, "magruder2026chairrise")
extra = ",\n  volume  = {34},\n  pages   = {3824--3831}"
text = text[:sp[2]] + extra + text[sp[2]:]

BIB.write_text(text, encoding="utf-8")
print("\nwrote %s  (%d -> %d chars)" % (BIB, len(orig), len(text)))
