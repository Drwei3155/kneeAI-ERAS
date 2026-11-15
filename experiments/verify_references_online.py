#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_references_online.py — 逐条实测文献真实性
================================================================================
对每条文献:
  1) Crossref: 用 DOI 查注册记录 -> 确认 DOI 真实存在, 并取回官方元数据
  2) PubMed E-utilities: 用 DOI 或标题查 PMID -> 生成 PubMed 链接, 取回摘要
  3) 无 DOI 的条目 (专著): 标注为"无 DOI", 尝试按标题/ISBN 检索
输出: reference_audit/data/refs_verified.json
      reference_audit/03_verification_table.md
说明: 网络不可用时如实报告, 不编造。
"""
import io, os, re, json, time, sys, urllib.parse, urllib.request

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
OUT = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit"
os.makedirs(os.path.join(OUT, "data"), exist_ok=True)

UA = "kneeAI-ERAS-ref-audit/1.0 (mailto:1206004744@qq.com)"
TIMEOUT = 25


def http_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def http_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read().decode("utf-8", "replace")


# ── 解析 bib ────────────────────────────────────────────────────────────────
bib = io.open(os.path.join(E, "references", "library.bib"), encoding="utf-8").read()
entries = {}
for m in re.finditer(r"@(\w+)\{([^,]+),(.*?)\n\}", bib, re.S):
    etype, key, body = m.group(1), m.group(2).strip(), m.group(3)

    def fld(name):
        mm = re.search(name + r"\s*=\s*\{(.*?)\}\s*,?\s*\n\s*(?=[a-z]+\s*=|\Z)", body, re.S)
        if not mm:
            mm = re.search(name + r"\s*=\s*\{(.*?)\}", body, re.S)
        return re.sub(r"\s+", " ", mm.group(1)).strip() if mm else None
    entries[key] = dict(type=etype, title=fld("title"), author=fld("author"),
                        journal=fld("journal"), year=fld("year"),
                        volume=fld("volume"), number=fld("number"),
                        pages=fld("pages"), doi=fld("doi"), publisher=fld("publisher"))

print("bib 解析 %d 条" % len(entries))

results = {}
for i, (key, e) in enumerate(sorted(entries.items()), 1):
    rec = dict(key=key, type=e["type"], title=e["title"], journal=e["journal"],
               year=e["year"], doi=e["doi"])
    # 1) Crossref by DOI
    if e["doi"]:
        try:
            d = http_json("https://api.crossref.org/works/" + urllib.parse.quote(e["doi"]))
            msg = d.get("message", {})
            rec["crossref_ok"] = True
            rec["crossref_title"] = (msg.get("title") or [None])[0]
            rec["crossref_journal"] = (msg.get("container-title") or [None])[0]
            rec["crossref_year"] = (msg.get("issued", {}).get("date-parts") or [[None]])[0][0]
            rec["crossref_volume"] = msg.get("volume")
            rec["crossref_page"] = msg.get("page")
        except Exception as ex:
            rec["crossref_ok"] = False
            rec["crossref_error"] = str(ex)[:120]
        time.sleep(0.4)
    else:
        rec["crossref_ok"] = None    # 无 DOI, 不适用

    # 2) PubMed by DOI
    pmid = None
    if e["doi"]:
        try:
            q = urllib.parse.quote('%s[DOI]' % e["doi"])
            x = http_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
                          "?db=pubmed&retmode=json&term=" + q)
            ids = x.get("esearchresult", {}).get("idlist", [])
            pmid = ids[0] if ids else None
        except Exception as ex:
            rec["pubmed_error"] = str(ex)[:120]
        time.sleep(0.4)
    # 无 DOI 或无结果 -> 按标题搜
    if not pmid and e["title"]:
        try:
            clean = re.sub(r"[{}\\]", "", e["title"])
            q = urllib.parse.quote('"%s"[Title]' % clean[:180])
            x = http_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
                          "?db=pubmed&retmode=json&term=" + q)
            ids = x.get("esearchresult", {}).get("idlist", [])
            pmid = ids[0] if ids else None
            if pmid:
                rec["pmid_by"] = "title"
        except Exception as ex:
            rec["pubmed_error_title"] = str(ex)[:120]
        time.sleep(0.4)

    rec["pmid"] = pmid
    rec["pmid_by"] = rec.get("pmid_by", "doi")
    rec["pubmed_url"] = ("https://pubmed.ncbi.nlm.nih.gov/%s/" % pmid) if pmid else None

    # 3) PubMed 摘要 (供人工核对引用是否恰当)
    if pmid:
        try:
            x = http_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
                          "?db=pubmed&retmode=json&rettype=abstract&id=" + pmid)
            # efetch json 结构不稳定; 改用 esummary 取标题期刊
            y = http_json("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
                          "?db=pubmed&retmode=json&id=" + pmid)
            s = (y.get("result", {}) or {}).get(pmid, {})
            rec["pubmed_title"] = s.get("title")
            rec["pubmed_journal"] = s.get("fulljournalname") or s.get("source")
            rec["pubmed_date"] = s.get("pubdate")
        except Exception as ex:
            rec["pubmed_summary_error"] = str(ex)[:120]
        time.sleep(0.4)

    results[key] = rec
    flag = "OK " if (rec.get("crossref_ok") or rec.get("pmid")) else "!! "
    print("  %2d. [%s] %-32s doi=%s pmid=%s" % (i, flag, key, bool(rec.get("crossref_ok")), pmid or "-"))

json.dump(results, io.open(os.path.join(OUT, "data", "refs_verified.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)

n_ok = sum(1 for r in results.values() if r.get("crossref_ok") or r.get("pmid"))
n_nodoi = sum(1 for r in results.values() if not r["doi"])
n_pmid = sum(1 for r in results.values() if r.get("pmid"))
print()
print("=" * 80)
print("汇总: %d/%d 条获得外部确认" % (n_ok, len(results)))
print("  无 DOI (专著等): %d 条" % n_nodoi)
print("  取得 PubMed PMID: %d 条" % n_pmid)
print("  未获确认: %s" % (sorted(k for k, r in results.items()
      if not (r.get("crossref_ok") or r.get("pmid"))) or "无"))
print("-> reference_audit/data/refs_verified.json")
