# -*- coding: utf-8 -*-
"""
Author-list reconciliation: library.bib  vs  PubMed  vs  Crossref.

A single differing source is not evidence of an error - Crossref and PubMed both
contain metadata quirks (Crossref has been seen to store "Martin Bland" as one
family name, and to reorder authors). The script therefore classifies each
entry by how the two independent sources relate to the bib:

  CONFIRMED_ERROR  PubMed and Crossref agree with each other and BOTH differ
                   from the bib  -> the bib is wrong
  LIKELY_ERROR     only one source available, and it differs from the bib
  COUNT_DIFFERS    first author agrees but the number of authors differs
                   (checked against each source separately)
  SOURCE_QUIRK     the two sources disagree with each other; bib matches one
  OK               both sources agree with the bib
"""
import json
import re
import ssl
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()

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


def norm(s):
    s = re.sub(r"\\[a-zA-Z]+\s*", "", s)
    s = re.sub(r"[\\{}~'`^\"=.]", "", s)
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip().lower()


def bib_surnames(key):
    a = bib_field(key, "author")
    if not a:
        return []
    out = []
    for part in re.split(r"\s+and\s+", a):
        part = part.strip()
        if not part:
            continue
        sur = part.split(",")[0].strip() if "," in part else part.split()[-1]
        out.append(norm(sur))
    return out


def cr_surnames(doi):
    if not doi:
        return None
    for attempt in range(3):
        try:
            url = ("https://api.crossref.org/works/" + urllib.parse.quote(doi)
                   + "?mailto=reference-audit@kneeai-eras.invalid")
            req = urllib.request.Request(url, headers={"User-Agent": "kneeAI-ERAS-audit/1.0"})
            m = json.loads(urllib.request.urlopen(req, timeout=60, context=CTX).read().decode())["message"]
            return [norm(a.get("family") or "") for a in m.get("author", [])]
        except Exception:
            time.sleep(2)
    return None


def tail_match(a, b):
    """'loeza magana' vs 'magana' -> True (Crossref stores only the last surname)."""
    return a == b or a.endswith(" " + b) or b.endswith(" " + a)


results = []
for key in sorted(refs):
    ba = bib_surnames(key)
    if not ba:
        continue
    pm = refs[key].get("pmid")
    pa = [norm(s) for s in abstracts.get(pm, {}).get("author_surnames", [])] if pm else []
    doi = bib_field(key, "doi") or refs[key].get("doi")
    ca = cr_surnames(doi) if doi else None
    if ca:
        ca = [c for c in ca if c]
    time.sleep(0.4)

    f_ok_pm = (not pa) or tail_match(ba[0], pa[0])
    f_ok_cr = (not ca) or tail_match(ba[0], ca[0])
    n_ok_pm = (not pa) or len(ba) == len(pa)
    n_ok_cr = (not ca) or len(ba) == len(ca)

    verdict = "OK"
    if pa and ca and not f_ok_pm and not f_ok_cr and tail_match(pa[0], ca[0]):
        verdict = "CONFIRMED_ERROR"
    elif pa and ca and (not f_ok_pm) != (not f_ok_cr):
        verdict = "SOURCE_QUIRK"
    elif (pa and not f_ok_pm) or (ca and not f_ok_cr):
        verdict = "LIKELY_ERROR"
    elif (not n_ok_pm) or (not n_ok_cr):
        verdict = "COUNT_DIFFERS"
    results.append({
        "key": key, "verdict": verdict,
        "bib": ba, "pubmed": pa, "crossref": ca,
        "first_ok_pubmed": f_ok_pm, "first_ok_crossref": f_ok_cr,
        "count_ok_pubmed": n_ok_pm, "count_ok_crossref": n_ok_cr,
    })

order = {"CONFIRMED_ERROR": 0, "LIKELY_ERROR": 1, "COUNT_DIFFERS": 2,
         "SOURCE_QUIRK": 3, "OK": 4}
results.sort(key=lambda r: (order[r["verdict"]], r["key"]))

print("=" * 112)
print("AUTHOR-LIST RECONCILIATION   (bib vs PubMed vs Crossref)")
print("=" * 112)
for r in results:
    if r["verdict"] == "OK":
        continue
    print("\n### %s   [%s]" % (r["key"], r["verdict"]))
    print("   bib      (%2d): %s" % (len(r["bib"]), ", ".join(r["bib"])))
    print("   pubmed   (%2d): %s" % (len(r["pubmed"]), ", ".join(r["pubmed"]) or "-"))
    print("   crossref (%2d): %s" % (len(r["crossref"] or []), ", ".join(r["crossref"] or []) or "-"))

from collections import Counter
c = Counter(r["verdict"] for r in results)
print("\n" + "=" * 112)
print("SUMMARY over %d entries with an author field:" % len(results))
for k in ["CONFIRMED_ERROR", "LIKELY_ERROR", "COUNT_DIFFERS", "SOURCE_QUIRK", "OK"]:
    print("   %-16s %d" % (k, c.get(k, 0)))

(DATA / "author_reconciliation.json").write_text(
    json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
print("\nwrote", DATA / "author_reconciliation.json")
