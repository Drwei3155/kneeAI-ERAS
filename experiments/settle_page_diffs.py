# -*- coding: utf-8 -*-
"""Settle the two page-number disagreements with the Crossref record itself."""
import json
import ssl
import urllib.parse
import urllib.request

try:
    import certifi
    CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    CTX = ssl.create_default_context()

DOIS = {
    "liao2023epidemiology": "10.1186/s13018-023-03600-3",
    "navandar2020aclbarriers": "10.1186/s40798-020-00258-7",
    "drouin2004reliability": "10.1007/s00421-003-0933-0",
    "moissenet2014three": "10.1016/j.jbiomech.2013.10.015",
}

for key, doi in DOIS.items():
    url = ("https://api.crossref.org/works/" + urllib.parse.quote(doi)
           + "?mailto=reference-audit@kneeai-eras.invalid")
    req = urllib.request.Request(url, headers={"User-Agent": "kneeAI-ERAS-audit/1.0"})
    m = json.loads(urllib.request.urlopen(req, timeout=60, context=CTX).read().decode())["message"]
    print("=" * 90)
    print("%s   %s" % (key, doi))
    print("  title      : %s" % (m.get("title") or [""])[0])
    print("  container  : %s" % (m.get("container-title") or [""])[0])
    print("  volume     : %s   issue: %s" % (m.get("volume"), m.get("issue")))
    print("  page       : %s" % m.get("page"))
    print("  article-no : %s" % m.get("article-number"))
    print("  year       : %s" % (m.get("issued") or {}).get("date-parts"))
    print("  published  : print=%s online=%s" % (
        (m.get("published-print") or {}).get("date-parts"),
        (m.get("published-online") or {}).get("date-parts")))
