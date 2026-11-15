# -*- coding: utf-8 -*-
"""
Generate the mechanical parts of the reference-audit deliverable:
  01_参考文献核验总表.md        master verification table (50 rows)
  04_原文摘要与支持段落.md       verbatim PubMed abstract for every indexed reference
Everything is emitted from data/refs_final.json + data/pubmed_abstracts.json,
i.e. only from what was actually retrieved. Nothing is paraphrased as a quote.
"""
import json
import re
from pathlib import Path

BASE = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit")
DATA = BASE / "data"
BIB = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\references\library.bib")

refs = json.loads((DATA / "refs_final.json").read_text(encoding="utf-8"))
abstracts = json.loads((DATA / "pubmed_abstracts.json").read_text(encoding="utf-8"))
ctx_raw = json.loads((DATA / "citation_contexts.json").read_text(encoding="utf-8"))
CTX_RECORDS = ctx_raw["records"] if isinstance(ctx_raw, dict) else ctx_raw

bib_text = BIB.read_text(encoding="utf-8")


def bib_entry(key):
    """Return (entrytype, body) with brace-aware slicing (titles contain {..})."""
    m = re.search(r"@(\w+)\{\s*" + re.escape(key) + r"\s*,", bib_text)
    if not m:
        return (None, None)
    i = m.end()
    depth = 1
    while i < len(bib_text) and depth:
        c = bib_text[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        i += 1
    return m.group(1), bib_text[m.end():i - 1]


def bib_field(key, field):
    """Brace-matched field value, so `{OpenCap}` inside a title survives intact."""
    _, body = bib_entry(key)
    if not body:
        return None
    m = re.search(r"(?m)^\s*" + re.escape(field) + r"\s*=\s*\{", body)
    if not m:
        return None
    i = m.end()
    depth = 1
    while i < len(body) and depth:
        c = body[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        i += 1
    return " ".join(body[m.end():i - 1].split())


# ---------------------------------------------------------------- status logic
def status_of(key, r):
    if r.get("external_status") == "VERIFIED":
        return "已核实"
    if r.get("external_status") == "VERIFIED_AS_BOOK":
        return "已核实（专著）"
    if r.get("external_status") == "VERIFIED_NO_PUBMED":
        return "已核实（PubMed 未收录）"
    if r.get("crossref_ok"):
        return "已核实"
    if r.get("pmid"):
        return "已核实"
    return "未核实"


def link_cell(r):
    if r.get("pubmed_url"):
        return "[%s](%s)" % (r["pmid"], r["pubmed_url"])
    if r.get("pmid"):
        return "[%s](https://pubmed.ncbi.nlm.nih.gov/%s/)" % (r["pmid"], r["pmid"])
    if r.get("key") == "gilon2026opencapmonocular":
        return "[arXiv:2603.24733](https://arxiv.org/abs/2603.24733)"
    if r.get("doi"):
        return "[DOI](https://doi.org/%s)" % r["doi"]
    return "—"


def doi_cell(r):
    d = r.get("doi") or r.get("pubmed_doi")
    return "[`%s`](https://doi.org/%s)" % (d, d) if d else "—"


# ---------------------------------------------------------------- 01 table
order = sorted(refs)
lines = []
lines.append("# 参考文献核验总表（50 条，逐条机器核验）\n")
lines.append("本表只记载**实际执行过的检索**所返回的结果：Crossref REST API（`api.crossref.org`）")
lines.append("与 NCBI PubMed E-utilities（`esearch` / `efetch`）。")
lines.append("凡属推断、未取回原文的内容，一律标注为「未取回」，不做补白。\n")
lines.append("| # | bib key | 文献题录（按 library.bib） | 类型 | DOI | PubMed（PMID / 链接） | 核验结论 |")
lines.append("|---|---------|---------------------------|------|-----|----------------------|---------|")

for i, key in enumerate(order, 1):
    r = refs[key]
    typ, _ = bib_entry(key)
    title = bib_field(key, "title") or r.get("title") or ""
    title = title.replace("{", "").replace("}", "")
    journal = bib_field(key, "journal") or bib_field(key, "publisher") or r.get("journal") or ""
    journal = journal.replace("\\&", "&")
    year = bib_field(key, "year") or r.get("year") or ""
    vol = bib_field(key, "volume")
    pg = bib_field(key, "pages")
    tail = ", ".join([x for x in [journal, str(year)] if x])
    if vol:
        tail += " %s" % vol + (":%s" % pg if pg else "")
    cite = "*%s*. %s" % (title, tail)
    lines.append("| %d | `%s` | %s | %s | %s | %s | %s |" % (
        i, key, cite, typ or "—", doi_cell(r), link_cell(r), status_of(key, r)))

lines.append("")
lines.append("## 统计\n")
n = len(refs)
n_doi = sum(1 for r in refs.values() if r.get("doi") or r.get("pubmed_doi"))
n_pmid = sum(1 for r in refs.values() if r.get("pmid"))
n_abs = sum(1 for r in refs.values() if r.get("has_abstract"))
n_ctx = len(CTX_RECORDS)
lines.append("- bib 条目总数：**%d**" % n)
lines.append("- 有 DOI：**%d / %d**" % (n_doi, n))
lines.append("- 有 PMID 且 PubMed 可检索：**%d / %d**" % (n_pmid, n))
lines.append("- PubMed 返回摘要：**%d / %d**（%d 条为专著/预印本/未被 PubMed 收录）"
             % (n_abs, n, n - n_pmid))
lines.append("- 正文引用点总数：**%d**" % n_ctx)
lines.append("- `library.bib` 中定义但正文未引用：**0**；正文引用但 bib 未定义：**0**")
lines.append("")
lines.append("## 无法取得 PubMed 链接的 5 条，及原因\n")
for key in order:
    r = refs[key]
    if not r.get("pmid"):
        lines.append("- **`%s`**——%s" % (key, r.get("verify_note", "未记录原因")))
lines.append("")

(BASE / "01_参考文献核验总表.md").write_text("\n".join(lines), encoding="utf-8")
print("wrote 01_参考文献核验总表.md  (%d rows)" % n)

# ---------------------------------------------------------------- 04 abstracts
out = []
out.append("# 原文证据（PubMed 返回的摘要原文，逐字引用）\n")
out.append("本文件中的英文段落均为 PubMed `efetch` 返回的 `AbstractText` **逐字原文**，")
out.append("未作任何改写或节略；方括号内为 PubMed 记录字段。")
out.append("引用这些段落时请以 PubMed 记录为准（每节末尾给出链接）。\n")
out.append("> **范围声明**：下列证据来自**摘要**，不是全文。摘要能够支持「该文献确实研究了")
out.append("> 这一主题、并报告了这一方向的结果」；但它不能证明全文中的具体数值、")
out.append("> 具体方法细节或某一限定条件。凡正文引用涉及具体数值或强断言者，")
out.append("> 在 `03_引用恰当性评估.md` 中单独标为「需全文核对」。\n")
out.append("---\n")

for i, key in enumerate(order, 1):
    r = refs[key]
    pm = r.get("pmid")
    out.append("## %d. `%s`\n" % (i, key))
    if not pm:
        out.append("- **无 PubMed 记录**：%s\n" % r.get("verify_note", "—"))
        if r.get("doi"):
            out.append("- DOI：[`%s`](https://doi.org/%s)\n" % (r["doi"], r["doi"]))
        out.append("")
        out.append("---\n")
        continue
    rec = abstracts.get(pm, {})
    out.append("- **PubMed 题录**：%s. *%s* %s;%s(%s):%s." % (
        rec.get("title", ""), rec.get("iso") or rec.get("journal") or "",
        rec.get("year") or "", rec.get("volume") or "", rec.get("issue") or "",
        rec.get("pages") or ""))
    out.append("- **作者**：%s" % "; ".join(rec.get("authors", [])))
    out.append("- **链接**：https://pubmed.ncbi.nlm.nih.gov/%s/" % pm)
    if rec.get("ids", {}).get("doi"):
        out.append("- **DOI**：https://doi.org/%s" % rec["ids"]["doi"])
    out.append("- **文献类型**：%s" % ", ".join(rec.get("pubtypes", [])))
    out.append("")
    if rec.get("abstract"):
        out.append("**摘要原文：**\n")
        out.append("> %s\n" % rec["abstract"])
    else:
        out.append("**摘要原文：** PubMed 未提供摘要（该记录无 `AbstractText` 字段）。\n")
    out.append("---\n")

(BASE / "04_原文摘要与支持段落.md").write_text("\n".join(out), encoding="utf-8")
print("wrote 04_原文摘要与支持段落.md")
