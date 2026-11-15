#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_special_cases.py — 对未获确认/无 PMID 的条目做专门核查
================================================================================
待查:
  zajac1989muscle            — 被引多次, 却是 bib 中唯一无 DOI 的期刊文章 -> 关键
  dvir2004isokinetics        — 专著, 无 DOI
  perry2010gait              — 专著, 无 DOI
  gilon2026opencapmonocular  — 预印本, 无 DOI
  magruder2026chairrise      — 期刊文章, 无 DOI
  bland1986ba                — 有 DOI 但无 PMID (The Lancet 1986)
  loeza2023hq                — 有 DOI 但无 PMID (Apunts Sports Medicine)
  winter2009biomechanics     — 专著, 有 DOI 但无 PMID
"""
import io, os, re, json, time, urllib.parse, urllib.request

OUT = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit"
UA = "kneeAI-ERAS-ref-audit/1.0 (mailto:1206004744@qq.com)"

def j(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))

def pubmed_search(term):
    q = urllib.parse.quote(term)
    x = j("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
          "?db=pubmed&retmode=json&retlimit=5&term=" + q)
    return x.get("esearchresult", {}).get("idlist", [])

def cr_bib(term):
    try:
        d = j("https://api.crossref.org/works?rows=3&query.bibliographic=" + urllib.parse.quote(term))
        return [(i.get("DOI"), (i.get("title") or [None])[0],
                 (i.get("container-title") or [None])[0],
                 (i.get("issued", {}).get("date-parts") or [[None]])[0][0])
                for i in d.get("message", {}).get("items", [])]
    except Exception as e:
        return [("ERR", str(e)[:90], None, None)]

CASES = [
 ("zajac1989muscle", "Zajac Muscle and tendon properties models scaling application biomechanics motor control",
  "Zajac FE[Author] AND muscle and tendon[Title]"),
 ("dvir2004isokinetics", "Dvir Isokinetics Muscle Testing Interpretation and Clinical Applications",
  "Dvir Z[Author] AND isokinetics[Title]"),
 ("perry2010gait", "Perry Burnfield Gait Analysis Normal and Pathological Function",
  "Perry J[Author] AND gait analysis[Title]"),
 ("gilon2026opencapmonocular", "Gilon OpenCap Monocular 3D human kinematics single smartphone video",
  "OpenCap[Title] AND monocular[Title]"),
 ("magruder2026chairrise", "Magruder Smartphone video knee extension moments chair rise MRI quadriceps",
  "Magruder[Author] AND chair rise[Title]"),
 ("bland1986ba", "Bland Altman Statistical methods for assessing agreement between two methods of clinical measurement Lancet",
  "Bland JM[Author] AND Altman DG[Author] AND statistical methods[Title]"),
 ("loeza2023hq", "Loeza Magana Hamstrings quadriceps ratio isokinetic tests looking wrong direction",
  "hamstrings[Title] AND quadriceps ratio[Title]"),
 ("winter2009biomechanics", "Winter Biomechanics and Motor Control of Human Movement",
  "Winter DA[Author] AND biomechanics[Title]"),
]

report = {}
for key, cr_term, pm_term in CASES:
    print("=" * 88)
    print(key)
    print("=" * 88)
    print("  Crossref 检索:")
    for doi, title, jr, yr in cr_bib(cr_term):
        print("    DOI=%-34s %s (%s, %s)" % (str(doi)[:34], str(title)[:62], str(jr)[:34], yr))
    time.sleep(0.6)
    print("  PubMed 检索 (%s):" % pm_term)
    ids = pubmed_search(pm_term)
    if ids:
        y = j("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
              "?db=pubmed&retmode=json&id=" + ",".join(ids))
        for pid in ids:
            s = (y.get("result", {}) or {}).get(pid, {})
            print("    PMID %-10s %s" % (pid, str(s.get("title"))[:70]))
            print("               %s | %s" % (s.get("fulljournalname") or s.get("source"), s.get("pubdate")))
    else:
        print("    无结果")
    report[key] = dict(crossref=cr_bib(cr_term) if False else None, pmids=ids)
    time.sleep(0.6)
    print()

json.dump(report, io.open(os.path.join(OUT, "data", "special_cases.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
