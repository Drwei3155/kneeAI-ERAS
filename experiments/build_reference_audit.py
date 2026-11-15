# -*- coding: utf-8 -*-
"""
Consolidate the reference audit.

1. Start from data/refs_verified.json (Crossref pass 1).
2. Apply the resolutions established in passes 1-3 for the special cases:
     zajac1989muscle        -> PMID 2676342 (Crossref has no record; Crit Rev Biomed Eng 1989)
     magruder2026chairrise  -> DOI 10.1109/TNSRE.2026.3728290, PMID 42658693, 34:3824-3831
     bland1986ba            -> PMID 2868172
     gilon2026opencapmonocular -> arXiv:2603.24733v1 (2026-03-25), confirmed via arXiv API
     dvir2004isokinetics    -> book; Crossref registers only the Routledge 3rd ed 2025
     perry2010gait          -> book; Crossref registers only the CRC Press 2nd ed reissue 2024
     winter2009biomechanics -> book DOI 10.1002/9780470549148 (Wiley 2009)
     loeza2023hq            -> DOI confirmed, journal not indexed in PubMed
3. Fetch the real PubMed record (incl. abstract) for every PMID we now hold.
4. Write data/refs_final.json and data/pubmed_abstracts.json.
"""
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

BASE = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit")
DATA = BASE / "data"
UA = "kneeAI-ERAS-reference-audit/1.0"
MAILTO = "reference-audit@kneeai-eras.invalid"

# ------------------------------------------------------------------ resolutions
RESOLUTIONS = {
    "zajac1989muscle": dict(
        pmid="2676342", pmid_by="pubmed_title_author_search",
        pubmed_url="https://pubmed.ncbi.nlm.nih.gov/2676342/",
        external_status="VERIFIED",
        verify_note="Crossref holds no record for this 1989 review. PubMed (author+title "
                    "search) returns exactly one match: Zajac FE, Crit Rev Biomed Eng "
                    "1989;17(4):359-411. Volume/issue/pages in library.bib match PubMed "
                    "field for field. No DOI exists (pre-DOI era for this journal)."),
    "magruder2026chairrise": dict(
        doi="10.1109/TNSRE.2026.3728290", pmid="42658693", pmid_by="pubmed_author_title_search",
        pubmed_url="https://pubmed.ncbi.nlm.nih.gov/42658693/",
        external_status="VERIFIED",
        verify_note="PubMed record: IEEE Trans Neural Syst Rehabil Eng 2026;34:3824-3831, "
                    "DOI 10.1109/TNSRE.2026.3728290. A medRxiv preprint of the same work "
                    "also exists (PMID 41959795, DOI 10.64898/2026.03.08.26347617); the "
                    "manuscript cites the peer-reviewed IEEE version."),
    "bland1986ba": dict(
        pmid="2868172", pmid_by="pubmed_author_title_search",
        pubmed_url="https://pubmed.ncbi.nlm.nih.gov/2868172/",
        external_status="VERIFIED",
        verify_note="Crossref + PubMed both confirm. Note on the volume field: PubMed "
                    "renders the Lancet volume as '1' (MEDLINE half-year convention); the "
                    "journal's own continuous volume for 1986 is 327, which is what "
                    "library.bib cites. Issue 8476 and pages 307-310 agree."),
    "gilon2026opencapmonocular": dict(
        external_status="VERIFIED",
        verify_note="arXiv API: arXiv:2603.24733v1, submitted 2026-03-25, title and all "
                    "three authors match library.bib exactly. Preprint, therefore not in "
                    "Crossref/PubMed. arXiv listing: https://arxiv.org/abs/2603.24733"),
    "dvir2004isokinetics": dict(
        external_status="VERIFIED_AS_BOOK",
        doi="10.4324/9781003380719",
        verify_note="Book, not indexed in PubMed. The 2nd edition (Churchill Livingstone, "
                    "2004; ISBN 9780443071997 / 0443071993) is confirmed by the AbeBooks and "
                    "OpenLibrary records. Crossref registers only the later Routledge "
                    "reissue, DOI 10.4324/9781003380719, which its metadata labels 'edition "
                    "3', 2025-05-09. library.bib cites the 2004 2nd edition; the DOI is "
                    "supplied here as the publisher's current registered object."),
    "perry2010gait": dict(
        external_status="VERIFIED_AS_BOOK",
        doi="10.1201/9781003525592",
        verify_note="Book, not indexed in PubMed. Crossref registers the CRC Press reissue, "
                    "DOI 10.1201/9781003525592, metadata edition 2, 2024-06-01, authors "
                    "Jacquelin Perry and Judith Burnfield - the same edition and author pair "
                    "as library.bib (SLACK Incorporated, 2010). The ISBN 9781556427664 of the "
                    "SLACK printing is confirmed by independent book registries."),
    "winter2009biomechanics": dict(
        external_status="VERIFIED_AS_BOOK",
        verify_note="Book. Crossref confirms DOI 10.1002/9780470549148, Wiley 2009, author "
                    "David A. Winter, ISBN 9780470549148. Crossref's edition-number field "
                    "reports '1' for this record, which does not reflect the print edition; "
                    "the 2009 Wiley printing is the 4th edition as cited."),
    "loeza2023hq": dict(
        external_status="VERIFIED_NO_PUBMED",
        verify_note="DOI 10.1016/j.apunsm.2023.100410 resolves in Crossref: Apunts Sports "
                    "Medicine 2023;58(218):100410, author list matches. Apunts Sports "
                    "Medicine is not indexed in PubMed, so no PMID exists for this article."),
}


def cr_get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def efetch(pmids):
    q = urllib.parse.urlencode({"db": "pubmed", "id": ",".join(pmids), "retmode": "xml"})
    return cr_get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?" + q)


def parse_article(art):
    """Parse one PubmedArticle.

    NOTE: every record carries a ReferenceList, and each cited reference has its
    own ArticleIdList (and sometimes its own AbstractText). A `.//` selector
    therefore leaks reference metadata into the article's own fields - in
    particular a dict comprehension over `.//ArticleIdList/ArticleId` keeps the
    LAST doi, i.e. a cited paper's. All article-level lookups below are anchored
    under MedlineCitation / PubmedData explicitly.
    """
    mc = art.find("MedlineCitation")
    pd = art.find("PubmedData")
    if mc is None:
        mc = art

    def t(path, node=mc):
        e = node.find(path)
        return e.text.strip() if e is not None and e.text else None

    # abstract may be split into labelled sections
    chunks = []
    for ab in mc.findall("Article/Abstract/AbstractText"):
        lab = ab.get("Label")
        txt = " ".join("".join(ab.itertext()).split())
        chunks.append(("%s: %s" % (lab, txt)) if lab else txt)

    authors = []
    surnames = []
    for a in mc.findall("Article/AuthorList/Author"):
        ln, fn, cn = a.findtext("LastName"), a.findtext("ForeName"), a.findtext("CollectiveName")
        if ln:
            authors.append(("%s %s" % (ln, (fn or ""))).strip())
            surnames.append(ln)
        elif cn:
            authors.append(cn)
            surnames.append(cn)

    ids = {}
    if pd is not None:
        for x in pd.findall("ArticleIdList/ArticleId"):
            ids[x.get("IdType")] = x.text

    return {
        "pmid": t("MedlineCitation/PMID") or t("PMID"),
        "title": " ".join((mc.findtext("Article/ArticleTitle") or "").split()),
        "authors": authors,
        "author_surnames": surnames,
        "journal": t("Article/Journal/Title"),
        "iso": t("Article/Journal/ISOAbbreviation"),
        "year": t("Article/Journal/JournalIssue/PubDate/Year")
                or t("Article/Journal/JournalIssue/PubDate/MedlineDate"),
        "volume": t("Article/Journal/JournalIssue/Volume"),
        "issue": t("Article/Journal/JournalIssue/Issue"),
        "pages": t("Article/Pagination/MedlinePgn") or t("Article/Pagination/StartPage"),
        "doi": ids.get("doi"),
        "ids": ids,
        "pubtypes": [p.text for p in mc.findall("Article/PublicationTypeList/PublicationType")],
        "abstract": " ".join(chunks) if chunks else None,
        "n_references": len(mc.findall("ReferenceList/Reference")),
    }


# ------------------------------------------------------------------ 1. merge
refs = json.loads((DATA / "refs_verified.json").read_text(encoding="utf-8"))
applied = []
for key, res in RESOLUTIONS.items():
    if key not in refs:
        print("!! resolution for unknown key:", key)
        continue
    refs[key].update(res)
    applied.append(key)
print("applied %d resolutions: %s" % (len(applied), ", ".join(applied)))

# ------------------------------------------------------------------ 2. abstracts
pmids = sorted({r["pmid"] for r in refs.values() if r.get("pmid")})
print("fetching %d PubMed records ..." % len(pmids))
records = {}
for i in range(0, len(pmids), 15):
    batch = pmids[i:i + 15]
    try:
        root = ET.fromstring(efetch(batch))
        n = 0
        for art in root.findall(".//PubmedArticle"):
            rec = parse_article(art)
            if rec["pmid"]:
                records[rec["pmid"]] = rec
                n += 1
        print("  batch %2d: requested %2d, parsed %2d" % (i // 15 + 1, len(batch), n))
    except Exception as exc:
        print("  batch %2d FAILED: %r" % (i // 15 + 1, exc))
    time.sleep(1.0)

print("total PubMed records parsed: %d / %d" % (len(records), len(pmids)))
missing = [p for p in pmids if p not in records]
if missing:
    print("!! no record returned for:", missing)

# attach abstract presence to each ref
for key, r in refs.items():
    p = r.get("pmid")
    if p and p in records:
        r["pubmed_title"] = records[p]["title"]
        r["pubmed_journal"] = records[p]["iso"]
        r["pubmed_year"] = records[p]["year"]
        r["pubmed_volume"] = records[p]["volume"]
        r["pubmed_issue"] = records[p]["issue"]
        r["pubmed_pages"] = records[p]["pages"]
        r["pubmed_doi"] = records[p]["ids"].get("doi")
        r["has_abstract"] = bool(records[p]["abstract"])
        r["pubmed_authors"] = records[p]["authors"]
        r["pubmed_pubtypes"] = records[p]["pubtypes"]
    elif p:
        r["has_abstract"] = False

# ------------------------------------------------------------------ 3. summary
n = len(refs)
has_pmid = [k for k, r in refs.items() if r.get("pmid")]
has_doi = [k for k, r in refs.items() if r.get("doi")]
verified = [k for k, r in refs.items() if r.get("external_status") or r.get("crossref_ok")]
print("\n--- summary ---")
print("references in bib            : %d" % n)
print("with DOI                     : %d" % len(has_doi))
print("with PMID                    : %d" % len(has_pmid))
print("externally confirmed (any)   : %d" % len(verified))
print("with PubMed abstract         : %d" % sum(1 for r in refs.values() if r.get("has_abstract")))
print("\nno PMID:")
for k in sorted(refs):
    if not refs[k].get("pmid"):
        print("   %-30s type=%-8s status=%s" % (k, refs[k].get("type"),
                                                refs[k].get("external_status", "-")))

(DATA / "refs_final.json").write_text(json.dumps(refs, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
(DATA / "pubmed_abstracts.json").write_text(json.dumps(records, ensure_ascii=False, indent=2),
                                            encoding="utf-8")
print("\nwrote", DATA / "refs_final.json")
print("wrote", DATA / "pubmed_abstracts.json")
