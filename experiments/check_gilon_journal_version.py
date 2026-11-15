# -*- coding: utf-8 -*-
"""Is there a peer-reviewed version of the OpenCap Monocular paper?"""
import json
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()

UA = "kneeAI-ERAS-audit/1.0"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        return r.read().decode("utf-8", "replace")


TITLE = "OpenCap Monocular 3D Human Kinematics and Musculoskeletal Dynamics from a Single Smartphone Video"

print("=" * 96)
print("1. Crossref: exact-title search")
print("=" * 96)
try:
    q = urllib.parse.urlencode({"query.bibliographic": TITLE, "rows": 8,
                                "select": "DOI,title,container-title,type,issued,publisher"})
    items = json.loads(get("https://api.crossref.org/works?" + q))["message"]["items"]
    for it in items:
        t = (it.get("title") or [""])[0]
        c = (it.get("container-title") or [""])[0]
        y = (it.get("issued") or {}).get("date-parts", [[None]])[0][0]
        print("  %-34s %-9s %-5s %s" % (it.get("DOI"), it.get("type"), y, (t or "")[:60]))
        if c:
            print("      container: %s" % c[:70])
except Exception as exc:
    print("  Crossref error:", repr(exc))

print()
print("=" * 96)
print("2. Crossref: same authors + 'monocular'")
print("=" * 96)
try:
    q = urllib.parse.urlencode({"query.author": "Uhlrich Gilon", "query.bibliographic": "monocular",
                                "rows": 8, "select": "DOI,title,type,issued"})
    for it in json.loads(get("https://api.crossref.org/works?" + q))["message"]["items"]:
        print("  %-34s %-9s %-5s %s" % (
            it.get("DOI"), it.get("type"),
            (it.get("issued") or {}).get("date-parts", [[None]])[0][0],
            ((it.get("title") or [""])[0])[:65]))
except Exception as exc:
    print("  Crossref error:", repr(exc))

print()
print("=" * 96)
print("3. PubMed: title search")
print("=" * 96)
try:
    q = urllib.parse.urlencode({"db": "pubmed", "term": 'OpenCap[Title] AND Monocular[Title]',
                                "retmode": "json", "retmax": 10})
    ids = json.loads(get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?" + q)
                     )["esearchresult"].get("idlist", [])
    print("  PMIDs: %s" % (ids or "none"))
    if ids:
        q2 = urllib.parse.urlencode({"db": "pubmed", "id": ",".join(ids), "retmode": "xml"})
        root = ET.fromstring(get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + q2))
        for art in root.findall(".//PubmedArticle"):
            print("   - PMID %s | %s | %s | %s" % (
                art.findtext(".//MedlineCitation/PMID"),
                " ".join((art.findtext(".//ArticleTitle") or "").split())[:70],
                art.findtext(".//Journal/ISOAbbreviation"),
                art.findtext(".//JournalIssue/PubDate/Year")))
except Exception as exc:
    print("  PubMed error:", repr(exc))

print()
print("=" * 96)
print("4. arXiv: latest version of 2603.24733 (has it been superseded?)")
print("=" * 96)
try:
    q = urllib.parse.urlencode({"id_list": "2603.24733"})
    raw = get("https://export.arxiv.org/api/query?" + q)
    ns = {"a": "http://www.w3.org/2005/Atom", "arx": "http://arxiv.org/schemas/atom"}
    root = ET.fromstring(raw)
    for e in root.findall("a:entry", ns):
        print("  title      : %s" % " ".join((e.findtext("a:title", "", ns) or "").split()))
        print("  published  : %s" % e.findtext("a:published", "", ns))
        print("  updated    : %s" % e.findtext("a:updated", "", ns))
        jr = e.findtext("arx:journal_ref", "", ns)
        doi = e.findtext("arx:doi", "", ns)
        print("  journal_ref: %s" % (jr or "(none — not yet published)"))
        print("  doi        : %s" % (doi or "(none)"))
        for c in e.findall("arx:comment", ns):
            print("  comment    : %s" % " ".join((c.text or "").split())[:140])
except Exception as exc:
    print("  arXiv error:", repr(exc))
