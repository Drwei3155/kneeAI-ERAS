# -*- coding: utf-8 -*-
"""Third pass: resolve the two clinical books cited by ISBN-less editions.

Sources used:
  * Crossref /works/{doi}  for the two Routledge/T&F DOIs that surfaced in pass 1
  * OpenLibrary  /isbn/{isbn}.json  as an independent bibliographic registry
Nothing here edits the .bib file; it only collects evidence for the audit table.
"""
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()

OUT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit\data")
MAILTO = "reference-audit@kneeai-eras.invalid"
UA = "kneeAI-ERAS-reference-audit/1.0 (mailto:%s)" % MAILTO


def get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (429, 503):
                time.sleep(3 * (i + 1))
                continue
            raise
    raise last


report = {"crossref_doi": {}, "openlibrary_isbn": {}}

print("#" * 88)
print("# Crossref: the two reissue DOIs surfaced in pass 1")
print("#" * 88)
for doi in ["10.4324/9781003380719", "10.1201/9781003525592"]:
    try:
        m = json.loads(get("https://api.crossref.org/works/" + urllib.parse.quote(doi)
                           + "?mailto=" + MAILTO))["message"]
        rec = {
            "doi": m.get("DOI"),
            "title": (m.get("title") or [""])[0],
            "subtitle": (m.get("subtitle") or [""])[0] if m.get("subtitle") else "",
            "container": (m.get("container-title") or [""])[0] if m.get("container-title") else "",
            "publisher": m.get("publisher"),
            "type": m.get("type"),
            "year": (m.get("issued") or {}).get("date-parts", [[None]])[0],
            "edition": m.get("edition-number"),
            "isbn": m.get("ISBN"),
            "author": [" ".join(filter(None, [a.get("given"), a.get("family")]))
                       for a in m.get("author", [])],
            "editor": [" ".join(filter(None, [a.get("given"), a.get("family")]))
                       for a in m.get("editor", [])],
            "original_title": m.get("original-title"),
        }
        report["crossref_doi"][doi] = rec
        print("\nDOI %s" % rec["doi"])
        print("  title      : %s %s" % (rec["title"], rec["subtitle"]))
        print("  publisher  : %s   type=%s   year=%s   ed=%s" % (
            rec["publisher"], rec["type"], rec["year"], rec["edition"]))
        print("  ISBN       : %s" % rec["isbn"])
        print("  author     : %s" % "; ".join(rec["author"]))
        print("  editor     : %s" % "; ".join(rec["editor"]))
        print("  orig title : %s" % rec["original_title"])
    except Exception as exc:
        report["crossref_doi"][doi] = {"error": repr(exc)}
        print("\nDOI %s FAILED: %r" % (doi, exc))
    time.sleep(2)

print("\n" + "#" * 88)
print("# OpenLibrary ISBN registry (independent of Crossref)")
print("#" * 88)
isbns = {
    "dvir2004isokinetics": ["9780443071998", "0443071997", "9780702027117"],
    "perry2010gait": ["9781556427664", "1556427660", "9781556427664"],
    "winter2009biomechanics": ["9780470398609"],
    "bland1986ba": [],  # article, no ISBN
}
for key, lst in isbns.items():
    if not lst:
        continue
    report["openlibrary_isbn"][key] = {}
    for isbn in dict.fromkeys(lst):
        try:
            d = json.loads(get("https://openlibrary.org/isbn/%s.json" % isbn))
            rec = {
                "title": d.get("title"),
                "subtitle": d.get("subtitle"),
                "publishers": d.get("publishers"),
                "publish_date": d.get("publish_date"),
                "edition_name": d.get("edition_name"),
                "number_of_pages": d.get("number_of_pages"),
                "isbn_13": d.get("isbn_13"),
                "isbn_10": d.get("isbn_10"),
                "authors": [k.get("key") for k in d.get("authors", [])],
                "key": d.get("key"),
            }
            report["openlibrary_isbn"][key][isbn] = rec
            print("\n[%s] ISBN %s -> FOUND" % (key, isbn))
            print("  %s%s | %s | %s | ed:%s | %s pp" % (
                rec["title"], " : " + rec["subtitle"] if rec["subtitle"] else "",
                rec["publishers"], rec["publish_date"], rec["edition_name"],
                rec["number_of_pages"]))
            print("  openlibrary key: %s" % rec["key"])
        except Exception as exc:
            report["openlibrary_isbn"][key][isbn] = {"error": repr(exc)}
            print("\n[%s] ISBN %s -> %r" % (key, isbn, exc))
        time.sleep(1)

(OUT / "special_cases_pass3.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("\nwrote", OUT / "special_cases_pass3.json")
