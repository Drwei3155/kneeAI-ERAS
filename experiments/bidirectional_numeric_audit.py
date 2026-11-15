# -*- coding: utf-8 -*-
"""
双向数值核查 (bidirectional numeric audit)

正查 稿→源：正文里每个带引用的数值断言，去被引文献里找。**搜量不搜数** ——
           先在源文中定位该断言所谈的「量」（如 "less quadriceps torque"），
           再看源文给出的数字是否与正文一致。上一轮搜 "43" 而漏掉 "40.9" 的
           错误正是因为搜了数、没搜量。
反查 源→稿：对每个被引文献，把源文中该量附近的**全部数字**列出来，与正文声称的
           数值并排显示，便于发现「源文有别的数、正文挑错了」的情况。

输出：reference_audit/双向数值核查报告.md（完整），控制台只打印需人工判断的条目。
"""
import json
import re
import sys
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
EXP = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments")
REFDIR = EXP / "paper-references"
CACHE = EXP / "_pdftext"
AUD = EXP / "reference_audit"
CACHE.mkdir(exist_ok=True)

# ---------------------------------------------------------------- 1. PDF -> text
def pdf_text(p: Path) -> str:
    c = CACHE / (p.stem[:120] + ".txt")
    if c.exists() and c.stat().st_size > 500:
        return c.read_text(encoding="utf-8", errors="replace")
    try:
        from pypdf import PdfReader
        r = PdfReader(str(p))
        t = " ".join((pg.extract_text() or "") for pg in r.pages)
    except Exception as exc:
        t = ""
        print("  !! extract failed %s: %r" % (p.name[:60], exc), file=sys.stderr)
    t = re.sub(r"\s+", " ", t)
    c.write_text(t, encoding="utf-8")
    return t


print("索引本地文献 ...", file=sys.stderr)
SOURCES = {}
for p in sorted(REFDIR.glob("*.pdf")):
    SOURCES[p.name] = pdf_text(p)
print("  已索引 %d 篇，文本合计 %d 字符"
      % (len(SOURCES), sum(len(v) for v in SOURCES.values())), file=sys.stderr)


# ---------------------------------------------------------------- 2. bib key -> PDF
def norm_tokens(s):
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return {w for w in s.split() if len(w) > 2}


bib = (MF / "references" / "library.bib").read_text(encoding="utf-8")
entries = {}
for m in re.finditer(r"@(\w+)\{\s*([^,]+),", bib):
    key = m.group(2).strip()
    i = m.end()
    d = 1
    while i < len(bib) and d:
        if bib[i] == "{":
            d += 1
        elif bib[i] == "}":
            d -= 1
        i += 1
    body = bib[m.end():i - 1]
    tm = re.search(r"(?m)^\s*title\s*=\s*\{", body)
    title = ""
    if tm:
        j = tm.end()
        d = 1
        while j < len(body) and d:
            if body[j] == "{":
                d += 1
            elif body[j] == "}":
                d -= 1
            j += 1
        title = re.sub(r"\s+", " ", body[tm.end():j - 1])
    entries[key] = title.replace("{", "").replace("}", "")

KEY2PDF, KEY2TXT = {}, {}
for key, title in entries.items():
    tt = norm_tokens(title)
    if not tt:
        continue
    best, score = None, 0.0
    for fname, text in SOURCES.items():
        ft = norm_tokens(fname)
        if not ft:
            continue
        s = len(tt & ft) / len(tt | ft)
        if s > score:
            best, score = fname, s
    if best and score >= 0.30:
        KEY2PDF[key] = (best, round(score, 2))
        KEY2TXT[key] = SOURCES[best]

# ---------------------------------------------------------------- 3. claims
BODY = (MF / "main.tex").read_text(encoding="utf-8").split(r"\begin{document}")[-1]
BODY += "\n" + (MF / "supplementary" / "supplementary.tex").read_text(encoding="utf-8")
BODY = re.sub(r"(?m)(?<!\\)%.*$", "", BODY)

sentences = re.split(r"(?<=[.;])\s+", re.sub(r"\s+", " ", BODY))
CITE = re.compile(r"\\cite[a-z]*\*?(?:\[[^\]]*\])*\{([^}]*)\}")

# 只核查「带单位」的数值：正文自己的结果值（bias、RMSE 等）与引用年份会淹没信号。
UNIT = (r"(?:\\?%|\\%|N\$\\cdot\$m|N·m|N\\?cdot\\?m|N\\? ?m|mm|cm|kg|ms|Hz|"
        r"\$\^\{?\\circ\}?\$|°|degrees?|BW|years?|months?|weeks?|days?|"
        r"s\b(?![a-z])|USD|N/cm\^?\{?2\}?|N\\? ?cm)")
# 数值 + 可选中括号 + 单位
CLAIM_NUM = re.compile(r"(\d+(?:\.\d+)?)\s*(?:\\?\$?\^?\{?\\?circ\}?\$?|~)?\s*" + UNIT)
YEAR = re.compile(r"^(?:19|20)\d{2}$")


def claim_values(sentence):
    out = []
    for m in CLAIM_NUM.finditer(sentence):
        v = m.group(1)
        if YEAR.match(v):
            continue
        out.append(v)
    return out


CLAIMS = []
skipped_multi = 0
for s in sentences:
    cites = CITE.findall(s)
    if not cites:
        continue
    keys = [k.strip() for c in cites for k in c.split(",")]
    vals = claim_values(s)
    if not vals:
        continue
    # 多引用句无法把数值归给某一篇，单独统计但不逐条核查
    if len(set(keys)) > 1:
        skipped_multi += 1
        continue
    CLAIMS.append((s.strip(), keys, vals))

# ---------------------------------------------------------------- 4. forward (稿→源)
# 量词：正文数值附近的实词，用于在源文中定位同一量
STOP = set("""the a an of in on for and or to with by from during using at as is are was were be been
that this these those we our it its their there than then when where which who whom whose not no
all any both each few more most other some such only own same so too very can will just should now
also however therefore thus hence although while whereas because since if whether between within
across among about above after again against below down up out off over under""".split())


def quantity_terms(sentence, exclude):
    """正文中可用于在源文里定位「量」的实词（排除数字与引用键）"""
    s = CITE.sub(" ", sentence)
    s = re.sub(r"\d+(?:\.\d+)?", " ", s)
    s = re.sub(r"[^A-Za-z\- ]", " ", s)
    words = [w for w in s.split() if len(w) > 3 and w.lower() not in STOP]
    return [w for w in words if w.lower() not in {e.lower() for e in exclude}]


def norm_num(x):
    try:
        return ("%.3f" % float(x)).rstrip("0").rstrip(".")
    except Exception:
        return x


REPORT = []
NEEDS = []
for sentence, keys, nums in CLAIMS:
    for k in keys:
        if k not in KEY2TXT:
            REPORT.append((k, "无本地 PDF", sentence, nums, []))
            continue
        src = KEY2TXT[k]
        src_nums = {norm_num(x) for x in re.findall(r"\d+(?:\.\d+)?", src)}
        missing = [n for n in nums if norm_num(n) not in src_nums]
        # 反查：用「量」在源文里定位，把源文的数字摆出来
        terms = quantity_terms(sentence, exclude=[k])
        anchors = []
        for i in range(len(terms) - 2):
            phrase = " ".join(terms[i:i + 3])
            for m in re.finditer(re.escape(phrase), src, re.I):
                seg = src[max(0, m.start() - 160):m.start() + 220]
                seg_nums = sorted({norm_num(x) for x in re.findall(r"\d+(?:\.\d+)?", seg)}, key=lambda z: float(z or 0))
                if seg_nums:
                    anchors.append((phrase, seg_nums, " ".join(seg.split())))
                    break
            if len(anchors) >= 3:
                break
        REPORT.append((k, "有 PDF", sentence, nums, missing, anchors))
        if missing:
            NEEDS.append((k, sentence, nums, missing, anchors))

# ---------------------------------------------------------------- 5. write report
lines = ["# 双向数值核查报告\n",
         "**正查（稿→源）**：正文每个带引用的数值断言，去被引文献中查找该数值。",
         "**反查（源→稿）**：用正文断言的「量」在源文中定位，列出源文给出的数字。\n",
         "判定：`✅` 数值在源文中逐字出现；`🔍` 数值未在源文中找到（**需人工判断**）；`➖` 本地无 PDF。\n",
         "> 说明：`🔍` 不等于错误。数值可能是推导值（如 100 − 20.0 = 80.0）、",
         "> 单位换算值、或位于源文的图片/表格中。须逐条人工核对。\n",
         "---\n"]
n_pdf = sum(1 for r in REPORT if r[1] == "有 PDF")
n_nopdf = len(REPORT) - n_pdf
lines.append("## 统计\n")
lines.append("- 单引用且带单位的数值断言：**%d** 条（另有 %d 条多引用句未逐条核查）" % (len(CLAIMS), skipped_multi))
lines.append("- 其中可在本地找到被引 PDF：**%d** 条；本地无 PDF：**%d** 条" % (n_pdf, n_nopdf))
lines.append("- 正查未命中（需人工判断）：**%d** 条\n" % len(NEEDS))

lines.append("## 需人工判断的条目\n")
for k, sentence, nums, missing, anchors in NEEDS:
    fn, sc = KEY2PDF.get(k, ("?", 0))
    lines.append("### `%s`  （匹配 %s, 相似度 %.2f）\n" % (k, fn[:70], sc))
    lines.append("- **正文**（声称 %s）：%s\n" % ("、".join(nums), sentence[:300]))
    lines.append("- **正查未命中**：%s\n" % "、".join(missing))
    if anchors:
        lines.append("- **源文中同一量的实际数字**：")
        for phrase, sn, seg in anchors:
            lines.append("  - 锚点 `%s` → 数字 %s" % (phrase, "、".join(sn) if sn else "无"))
            lines.append("    > %s" % seg[:230])
    else:
        lines.append("- **源文中未找到可比对的量词锚点**（需手工查阅）")
    lines.append("")

lines.append("## \u53cd\u67e5\uff1a\u6bcf\u6761\u65ad\u8a00\u5bf9\u5e94\u6e90\u6587\u4e2d\u7684\u5b9e\u9645\u6570\u5b57\n")
for row in REPORT:
    if len(row) < 6:
        continue
    k, tag, sentence, nums, missing, anchors = row
    fn, sc = KEY2PDF.get(k, ("?", 0))
    lines.append("### `%s`  \u2014  \u6b63\u6587 %s  %s\n"
                 % (k, "\u3001".join(nums), "\u2705 \u9010\u5b57\u547d\u4e2d" if not missing
                    else "[!] \u672a\u547d\u4e2d " + "\u3001".join(missing)))
    lines.append("- \u6b63\u6587\uff1a%s\n" % sentence[:260])
    lines.append("- \u5339\u914d\u6587\u732e\uff1a%s\uff08\u76f8\u4f3c\u5ea6 %.2f\uff09\n" % (fn[:70], sc))
    if anchors:
        lines.append("- \u6e90\u6587\u540c\u4e00\u91cf\u7684\u5b9e\u9645\u6570\u5b57\uff1a")
        for phrase, sn, seg in anchors:
            lines.append("  - `%s` \u2192 %s" % (phrase, "\u3001".join(sn) if sn else "\u65e0"))
    else:
        lines.append("- \u672a\u627e\u5230\u53ef\u6bd4\u5bf9\u7684\u91cf\u8bcd\u951a\u70b9")
    lines.append("")

(AUD / "双向数值核查报告.md").write_text("\n".join(lines), encoding="utf-8")

# ---------------------------------------------------------------- 6. console
print("=" * 100)
print("双向数值核查")
print("=" * 100)
print("单引用带单位数值断言 %d 条（多引用句 %d 条未逐条核查）；本地可查 %d 条；本地无 PDF %d 条"
      % (len(CLAIMS), skipped_multi, n_pdf, n_nopdf))
print("正查未命中 %d 条 —— 需人工判断" % len(NEEDS))
print()
for k, sentence, nums, missing, anchors in NEEDS:
    fn, sc = KEY2PDF.get(k, ("?", 0))
    print("-" * 100)
    print("[%s]  正文声称 %s   未在源文找到 %s" % (k, "、".join(nums), "、".join(missing)))
    print("   正文: %s" % sentence[:220])
    if anchors:
        for phrase, sn, seg in anchors[:2]:
            print("   源文锚点 '%s' 数字: %s" % (phrase, "、".join(sn)))
            print("      %s" % seg[:200])
print()
print("完整报告: reference_audit/双向数值核查报告.md")
