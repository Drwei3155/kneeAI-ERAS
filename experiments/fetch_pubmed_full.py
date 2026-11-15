# -*- coding: utf-8 -*-
"""Fetch full PubMed records for the PMIDs that matter for the audit table,
so volume / issue / pages / year in library.bib can be checked field by field."""
import json
import ssl
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()

OUT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit\data")
UA = "kneeAI-ERAS-reference-audit/1.0"

TARGETS = {
    "zajac1989muscle": "2676342",
    "magruder2026chairrise": "42658693",
    "magruder2026chairrise_preprint": "41959795",
    "bland1986ba": "2868172",
}


def efetch(pmid):
    q = urllib.parse.urlencode({"db": "pubmed", "id": pmid, "retmode": "xml"})
    req = urllib.request.Request("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + q,
                                 headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        return r.read().decode("utf-8", "replace")


def parse(xml):
    root = ET.fromstring(xml)
    art = root.find(".//PubmedArticle")
    if art is None:
        return None
    def txt(path, node=art):
        e = node.find(path)
        return e.text.strip() if e is not None and e.text else None
    pmid = txt(".//PMID")
    title = " ".join((art.findtext(".//ArticleTitle") or "").split())
    journal = txt(".//Journal/Title")
    iso = txt(".//Journal/ISOAbbreviation")
    year = txt(".//JournalIssue/PubDate/Year") or txt(".//JournalIssue/PubDate/MedlineDate")
    vol = txt(".//JournalIssue/Volume")
    iss = txt(".//JournalIssue/Issue")
    pages = txt(".//Pagination/MedlinePgn") or txt(".//Pagination/StartPage")
    authors = []
    for a in art.findall(".//AuthorList/Author"):
        ln, fn = a.findtext("LastName"), a.findtext("ForeName")
        if ln:
            authors.append("%s %s" % (ln, fn or ""))
    ids = {}
    for aid in art.findall(".//ArticleIdList/ArticleId"):
        ids[aid.get("IdType")] = aid.text
    pubtypes = [p.text for p in art.findall(".//PublicationType")]
    return {"pmid": pmid, "title": title, "journal": journal, "iso": iso, "year": year,
            "volume": vol, "issue": iss, "pages": pages, "authors": authors,
            "ids": ids, "pubtypes": pubtypes}


res = {}
for key, pmid in TARGETS.items():
    try:
        rec = parse(efetch(pmid))
        res[key] = rec
        print("=" * 88)
        print("%s   (PMID %s)" % (key, pmid))
        print("=" * 88)
        if not rec:
            print("   NO PubmedArticle element returned")
            continue
        print("  title   : %s" % rec["title"])
        print("  authors : %s" % "; ".join(rec["authors"]))
        print("  journal : %s  [%s]" % (rec["journal"], rec["iso"]))
        print("  cite    : %s;%s(%s):%s (%s)" % (
            rec["iso"], rec["year"], rec["volume"], rec["issue"], rec["pages"]))
        print("  ids     : %s" % json.dumps(rec["ids"], ensure_ascii=False))
        print("  types   : %s" % ", ".join(rec["pubtypes"]))
        print()
    except Exception as exc:
        res[key] = {"error": repr(exc)}
        print("!! %s failed: %r\n" % (key, exc))
    time.sleep(0.6)

(OUT / "pubmed_full_records.json").write_text(
    json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
print("wrote", OUT / "pubmed_full_records.json")
