# -*- coding: utf-8 -*-
"""
Second-pass (fixed) resolution for references the first pass could not settle.
 - arXiv API over HTTPS with a proper CA bundle (certifi when available)
 - Crossref ISBN lookups through the documented `filter=isbn:` form
 - slow, polite requests with backoff on 429
"""
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

OUT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit\data")
MAILTO = "reference-audit@kneeai-eras.invalid"
UA = "kneeAI-ERAS-reference-audit/1.0 (mailto:%s)" % MAILTO

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
    print("CA bundle: certifi", certifi.where())
except Exception as exc:                                   # pragma: no cover
    CTX = ssl.create_default_context()
    print("CA bundle: system default (%r)" % (exc,))


def get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code == 429:
                time.sleep(3 * (i + 1))
                continue
            raise
    raise last


def cr_works(params):
    params = dict(params)
    params.setdefault("mailto", MAILTO)
    return json.loads(get("https://api.crossref.org/works?" + urllib.parse.urlencode(params)))


def cr_isbn(isbn):
    return cr_works({"filter": "isbn:" + isbn, "rows": 5})


def arxiv(query, max_results=8):
    q = urllib.parse.urlencode({"search_query": query, "start": 0, "max_results": max_results})
    raw = get("https://export.arxiv.org/api/query?" + q)
    ns = {"a": "http://www.w3.org/2005/Atom", "arx": "http://arxiv.org/schemas/atom"}
    root = ET.fromstring(raw)
    return [{
        "id": e.findtext("a:id", "", ns),
        "title": " ".join((e.findtext("a:title", "", ns) or "").split()),
        "published": e.findtext("a:published", "", ns),
        "updated": e.findtext("a:updated", "", ns),
        "authors": [a.findtext("a:name", "", ns) for a in e.findall("a:author", ns)],
        "journal_ref": e.findtext("arx:journal_ref", "", ns),
        "doi": e.findtext("arx:doi", "", ns),
        "summary": " ".join((e.findtext("a:summary", "", ns) or "").split())[:400],
    } for e in root.findall("a:entry", ns)]


report = {}

print("\n" + "#" * 88)
print("# arXiv: gilon2026opencapmonocular")
print("#" * 88)
arx = {}
for label, q in [("id:2603.24733", "id:2603.24733"),
                 ('all:"OpenCap Monocular"', 'all:"OpenCap Monocular"'),
                 ("au:Gilon AND all:OpenCap", "au:Gilon AND all:OpenCap")]:
    try:
        rows = arxiv(q)
        arx[label] = rows
        print("\n-- %s  -> %d hit(s)" % (label, len(rows)))
        for r in rows:
            print("   %s  %s" % (r["id"].split("/abs/")[-1], r["published"][:10]))
            print("     %s" % r["title"])
            print("     authors: %s" % ", ".join(r["authors"]))
            if r["journal_ref"]:
                print("     journal_ref: %s" % r["journal_ref"])
            if r["doi"]:
                print("     doi: %s" % r["doi"])
    except Exception as exc:
        print("\n-- %s FAILED: %r" % (label, exc))
    time.sleep(3)

print("\n" + "#" * 88)
print("# Crossref ISBN lookups (filter=isbn:)")
print("#" * 88)
isbn_res = {}
for key, isbns in {
    "dvir2004isokinetics": ["9780443071998", "9780702027117"],
    "perry2010gait": ["9781556427664"],
    "winter2009biomechanics": ["9780470398609", "9780470549148"],
}.items():
    isbn_res[key] = {}
    for isbn in isbns:
        try:
            msg = cr_isbn(isbn)["message"]
            recs = []
            for it in msg["items"]:
                recs.append({
                    "doi": it.get("DOI"),
                    "title": (it.get("title") or [""])[0],
                    "publisher": it.get("publisher"),
                    "type": it.get("type"),
                    "year": (it.get("issued") or {}).get("date-parts", [[None]])[0][0],
                    "edition": it.get("edition-number"),
                    "isbn": it.get("ISBN"),
                    "author": [" ".join(filter(None, [a.get("given"), a.get("family")]))
                               for a in it.get("author", [])][:6],
                })
            isbn_res[key][isbn] = {"total": msg.get("total-results"), "items": recs}
            print("\n[%s] ISBN %s -> total=%s" % (key, isbn, msg.get("total-results")))
            for r in recs:
                print("   DOI=%s | %s | %s %s | ed.%s" % (
                    r["doi"], r["title"][:70], r["publisher"], r["year"], r["edition"]))
                print("      authors: %s" % ", ".join(r["author"]))
        except Exception as exc:
            isbn_res[key][isbn] = {"error": repr(exc)}
            print("\n[%s] ISBN %s FAILED: %r" % (key, isbn, exc))
        time.sleep(2)
    print()

report["arxiv"] = arx
report["isbn"] = isbn_res
(OUT / "special_cases_pass2.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("\nwrote", OUT / "special_cases_pass2.json")
