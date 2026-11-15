#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
submission_readiness.py — 投稿前阻塞项检查

在一个脚本里汇总所有「投稿前必须解决」的问题，避免只靠人工记忆：

  C1  占位符            [username] / [zenodo-doi] / TODO / XXX 等
  C2  标题一致性        英文稿 / 中文稿 / 补充材料 / cover letter 四处的标题是否同一
  C3  基金与作者贡献    声明「无资助」却又给某人记「Funding Acquisition / 经费获取」
  C4  数字一致性        cover letter 与补充材料里出现的数值是否都能在主稿中找到
  C5  数据可用性        statement 里声称的仓库 / DOI 是否仍是占位符或不存在
  C6  字数              Frontiers 口径的正文词数与上限对照
  C7  Git 状态          remote 是否配置、release tag 是否指向当前稿件、未提交项数量

用法:  python submission_readiness.py            # 全部检查
       python submission_readiness.py --json    # 额外输出 JSON
退出码 0 = 无阻塞项, 1 = 存在阻塞项。
"""
import json
import re
import subprocess
import sys
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
REPO = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
RELEASE_TAG = "v1.0-submission"
FRONTIERS_LIMIT = 12000          # Research Article, per Frontiers Article Types

TEX = {
    "main.tex": MF / "main.tex",
    "main_Chinese.tex": MF / "archive" / "CJTER_Chinese" / "main_Chinese.tex",
    "main_CJTER.tex": MF / "archive" / "CJTER_Chinese" / "main_CJTER.tex",
    "supplementary.tex": MF / "supplementary" / "supplementary.tex",
    "cover_letter.tex": MF / "cover_letter.tex",
}

BLOCKERS, WARNINGS, NOTES = [], [], []


def blocker(cid, msg):
    BLOCKERS.append((cid, msg))
    print("  [BLOCK] %s" % msg)


def warn(cid, msg):
    WARNINGS.append((cid, msg))
    print("  [WARN ] %s" % msg)


def ok(msg):
    print("  [ OK  ] %s" % msg)


def read(p):
    return p.read_text(encoding="utf-8") if p.exists() else ""


# --------------------------------------------------------------------- C1
print("=" * 100)
print("C1  占位符检查")
print("=" * 100)
PLACEHOLDER_PATTERNS = [r"\[username\]", r"\[zenodo-doi\]", r"\[your[^\]]*\]",
                        r"\bTODO\b", r"\bTBD\b", r"\bXXX+\b", r"待填", r"占位"]
found_any = False
for name, p in TEX.items():
    t = read(p)
    if not t:
        warn("C1", "%s 不存在" % name)
        continue
    for pat in PLACEHOLDER_PATTERNS:
        for m in re.finditer(pat, t):
            line = t[:m.start()].count("\n") + 1
            blocker("C1", "%s:%d 存在占位符 %r" % (name, line, m.group(0)))
            found_any = True
if not found_any:
    ok("5 个 tex 文件中未发现占位符")

# --------------------------------------------------------------------- C2
print()
print("=" * 100)
print("C2  标题一致性")
print("=" * 100)


def norm_title(s):
    s = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?", " ", s)
    s = s.replace("{", "").replace("}", "").replace("~", " ")
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return " ".join(s.split())


titles = {}

m = re.search(r"\\title\{(.*?)\n\s*\\author", read(TEX["main.tex"]), re.S)
if m:
    titles["main.tex"] = " ".join(m.group(1).split())
m = re.search(r"\\title\{\\textbf\{Supplementary Material\}.*?\n(.*?)\}\s*\n\s*\\author",
              read(TEX["supplementary.tex"]), re.S)
if m:
    titles["supplementary.tex"] = " ".join(m.group(1).split())
m = re.search(r"manuscript entitled\s*``(.*?)''", read(TEX["cover_letter.tex"]), re.S)
if m:
    titles["cover_letter.tex"] = " ".join(m.group(1).split())
for key in ("main_Chinese.tex", "main_CJTER.tex"):
    m = re.search(r"\\title\{(.*?)\}", read(TEX[key]), re.S)
    if m:
        titles[key] = " ".join(m.group(1).split())

for k, v in titles.items():
    print("  %-20s %s" % (k, v[:130]))

CJK = re.compile(r"[\u4e00-\u9fff]")


def is_cjk(s):
    return bool(CJK.search(s))


# 中文标题是英文标题的译文，按字符重合度比较没有意义。
# 因此分组比较：拉丁文标题互比，中文标题互比。
latin = {k: v for k, v in titles.items() if not is_cjk(v)}
cjk = {k: v for k, v in titles.items() if is_cjk(v)}

if "main.tex" not in latin:
    blocker("C2", "无法从 main.tex 提取标题")
else:
    ref = norm_title(latin["main.tex"])
    for k, v in latin.items():
        if k == "main.tex":
            continue
        if norm_title(v) != ref:
            sim = len(set(ref.split()) & set(norm_title(v).split())) / max(
                1, len(set(ref.split()) | set(norm_title(v).split())))
            blocker("C2", "%s 的标题与 main.tex 不一致（词重合度 %.2f）" % (k, sim))

if len(cjk) > 1:
    base_k = "main_Chinese.tex" if "main_Chinese.tex" in cjk else sorted(cjk)[0]
    ref_cjk = re.sub(r"\s+", "", cjk[base_k])
    for k, v in cjk.items():
        if k == base_k:
            continue
        if re.sub(r"\s+", "", v) != ref_cjk:
            blocker("C2", "%s 的中文标题与 %s 不一致" % (k, base_k))
    for k in cjk:
        NOTES.append("%s 中文标题需人工确认是否为英文标题的准确译文：%s" % (k, cjk[k]))
    print("  [note ] 中文标题为译文，需人工确认（脚本无法机器判定译文的准确性）")

if not any(c == "C2" for c, _ in BLOCKERS):
    ok("同语种标题一致（拉丁文 %d 处、中文 %d 处）" % (len(latin), len(cjk)))

# --------------------------------------------------------------------- C3
print()
print("=" * 100)
print("C3  基金声明 vs 作者贡献")
print("=" * 100)
NO_FUND = [r"no specific grant", r"no specific external funding",
           r"received no specific", r"未获得.{0,40}?资助", r"未获得来自任何资助机构",
           r"无资助", r"无.{0,6}经费", r"未获得.{0,40}?经费"]
FUND_ROLE = [r"Funding Acquisition", r"经费获取", r"基金获取", r"Funding acquisition",
             r"Grants? Acquisition"]
c3_hit = False
for name, p in TEX.items():
    t = read(p)
    if not t:
        continue
    says_none = any(re.search(x, t, re.I) for x in NO_FUND)
    claims_fund = [x for x in FUND_ROLE if re.search(x, t, re.I)]
    if says_none and claims_fund:
        at = re.search(claims_fund[0], t, re.I).start()
        line = t[:at].count("\n") + 1
        blocker("C3", "%s:%d 声明「无资助」但作者贡献里写了 %r —— 二者互斥"
                % (name, line, claims_fund[0]))
        c3_hit = True
    elif says_none:
        NOTES.append("%s: 声明无资助，作者贡献未出现经费角色" % name)
        print("  [note ] %s: 声明无资助，贡献里无经费角色（一致）" % name)
    elif claims_fund:
        NOTES.append("%s: 贡献含经费角色，但未找到「无资助」声明" % name)
        print("  [note ] %s: 贡献含经费角色，未见「无资助」声明" % name)
if not c3_hit:
    ok("未发现基金声明与作者贡献互斥")

# --------------------------------------------------------------------- C4
print()
print("=" * 100)
print("C4  cover letter / 补充材料 的数值是否都能在主稿中找到")
print("=" * 100)
main_t = read(TEX["main.tex"])
main_norm = re.sub(r"[\\{}$~]", "", main_t)
main_norm = main_norm.replace(",", "")          # 30,000 -> 30000
main_nums = set()
for m in re.finditer(r"\d+(?:\.\d+)?", main_norm):
    main_nums.add(m.group(0))

NUM_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*"
                    r"(N\$\\cdot\$m|N·m|%|\\%|kg|m\b|USD|mm|°|\$?\^\{?\\circ)")
for name in ("cover_letter.tex", "supplementary.tex"):
    t = read(TEX[name])
    if not t:
        continue
    absent = []
    for m in NUM_RE.finditer(t):
        val = m.group(1).replace(",", "")
        if val not in main_nums:
            absent.append((val, m.group(2), t[:m.start()].count("\n") + 1))
    if absent:
        # 补充材料本就承载主稿未展开的细节，因此「主稿中找不到」只作提示，
        # 不作阻塞；真正需要人工确认的是同一量在两处取值不同。
        for val, unit, ln in absent:
            NOTES.append("%s:%d 数值 %s %s 未在 main.tex 出现（可能为补充细节，需人工确认）"
                         % (name, ln, val, unit))
        print("  [note ] %s 有 %d 个带单位数值未在 main.tex 出现，已列为提示：" % (name, len(absent)))
        for val, unit, ln in absent:
            print("           L%-4d %s %s" % (ln, val, unit))
    else:
        ok("%s 的带单位数值均可在 main.tex 中找到" % name)

# --------------------------------------------------------------------- C5
print()
print("=" * 100)
print("C5  数据可用性声明的真实性")
print("=" * 100)
for name, p in TEX.items():
    t = read(p)
    if not t:
        continue
    for m in re.finditer(r"https?://(?:github\.com/\[username\]|doi\.org/\[zenodo-doi\])[^\s\\}]*", t):
        blocker("C5", "%s:%d 数据可用性声明引用了尚不存在的地址 %s"
                % (name, t[:m.start()].count("\n") + 1, m.group(0)))
    if re.search(r"release\s+\\texttt\{%s\}" % re.escape(RELEASE_TAG), t):
        NOTES.append("%s 声明 release %s" % (name, RELEASE_TAG))

# --------------------------------------------------------------------- C6
print()
print("=" * 100)
print("C6  字数（Frontiers 口径）")
print("=" * 100)


def strip_comments(s):
    return re.sub(r"(?m)(?<!\\)%.*$", "", s)


def count_en_body(t):
    """正文词数：去标题页、摘要、图表环境、参考文献与所有 LaTeX 命令。"""
    body = t.split(r"\begin{document}")[-1]
    body = strip_comments(body)
    # 去掉整个 thebibliography
    body = re.sub(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", " ", body, flags=re.S)
    # 去掉图表环境（含 caption）
    for env in ("figure", "figure*", "table", "table*", "tabular", "longtable", "verbatim"):
        body = re.sub(r"\\begin\{%s\}.*?\\end\{%s\}" % (env, env), " ", body, flags=re.S)
    # 去掉数学
    body = re.sub(r"\\\[.*?\\\]", " ", body, flags=re.S)
    body = re.sub(r"\$[^$]*\$", " X ", body)
    # 去掉命令
    body = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?(\{[^{}]*\})?", " ", body)
    words = [w for w in re.split(r"[\s~]+", body) if re.search(r"[A-Za-z]", w)]
    return len(words)


def count_en_all(t):
    """全文词数：正文 + 图表 caption + 参考文献条目，供对照。"""
    body = strip_comments(t.split(r"\begin{document}")[-1])
    body = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?(\{[^{}]*\})?", " ", body)
    body = re.sub(r"\$[^$]*\$", " X ", body)
    return len([w for w in re.split(r"[\s~]+", body) if re.search(r"[A-Za-z]", w)])


mt = read(TEX["main.tex"])
n_body = count_en_body(mt)
n_all = count_en_all(mt)

# 优先用编译后 PDF 的实测词数（期刊看到的就是它）；tex 计数作为后备与对照。
pdf_res = None
try:
    sys.path.insert(0, str(Path(__file__).parent))
    from pdf_wordcount import report as pdf_report
    pdf_res = pdf_report(MF / "main.pdf", verbose=False)
except Exception as exc:
    warn("C6", "无法从 PDF 计数（%r），改用 tex 估算" % exc)

if pdf_res and pdf_res.get("abstract_words"):
    n_abs_pdf = pdf_res["abstract_words"]
    print("  PDF 实测摘要词数（期刊上限 350）        : %d" % n_abs_pdf)
    if n_abs_pdf > 350:
        blocker("C6", "摘要 %d 词，超过期刊 350 词上限 %d 词" % (n_abs_pdf, n_abs_pdf - 350))
    elif n_abs_pdf > 340:
        warn("C6", "摘要 %d 词，接近 350 词上限" % n_abs_pdf)
    else:
        ok("摘要 %d 词，在 350 词上限内" % n_abs_pdf)
    n_body_pdf = pdf_res.get("body_words")
    print("  PDF 实测正文词数（Introduction→References）: %s" % n_body_pdf)
    print("  PDF 实测后置部分词数（参考文献等）        : %s" % pdf_res.get("backmatter_words"))
    print("  PDF 实测全文词数                          : %s" % pdf_res.get("total_words"))
    if n_body_pdf:
        if n_body_pdf > FRONTIERS_LIMIT:
            blocker("C6", "正文 %d 词已超 Frontiers ~%d 词上限（超出 %d 词）"
                    % (n_body_pdf, FRONTIERS_LIMIT, n_body_pdf - FRONTIERS_LIMIT))
        elif n_body_pdf > FRONTIERS_LIMIT * 0.9:
            warn("C6", "正文 %d 词已达上限的 %.0f%%"
                 % (n_body_pdf, 100.0 * n_body_pdf / FRONTIERS_LIMIT))
        else:
            ok("正文 %d 词，在上限内" % n_body_pdf)

print("  main.tex 正文词数（tex 估算，含 caption）: %d" % n_body)
print("  main.tex 全文词数（tex 估算）            : %d" % n_all)
for key in ("main_Chinese.tex", "main_CJTER.tex"):
    hz = len(re.findall(r"[\u4e00-\u9fff]", read(TEX[key])))
    print("  %-18s 汉字数: %d" % (key, hz))
NOTES.append("字数以编译后 PDF 的 pdftotext 实测为准；结构化摘要的小标题"
             "（Background/Objective/Methods/Results/Conclusion）已计入")

# --------------------------------------------------------------------- C7
print()
print("=" * 100)
print("C7  Git 与 release tag 状态")
print("=" * 100)


def git(*args):
    try:
        r = subprocess.run(["git"] + list(args), cwd=str(REPO), capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=60)
        return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()
    except Exception as exc:
        return 1, "", repr(exc)


if not (REPO / ".git").exists():
    blocker("C7", "%s 不是 git 仓库" % REPO)
else:
    rc, out, _ = git("remote", "-v")
    if not out:
        blocker("C7", "未配置 git remote —— 稿件与 release 均无公开地址，"
                      "Data Availability / cover letter 中的 GitHub 链接无法成立")
    else:
        ok("remote: %s" % out.splitlines()[0])

    rc, out, _ = git("tag", "--list", RELEASE_TAG)
    if not out:
        blocker("C7", "release tag %s 不存在" % RELEASE_TAG)
    else:
        ok("tag %s 存在" % RELEASE_TAG)
        # 比较 tag 中的 main.tex 与工作区
        rc, tagged, err = git("show", "%s:experiments/manuscript_frontiers/main.tex" % RELEASE_TAG)
        if rc != 0:
            warn("C7", "无法读取 tag 中的 main.tex: %s" % err[:120])
        else:
            if tagged.strip() == read(TEX["main.tex"]).strip():
                ok("tag %s 中的 main.tex 与工作区一致" % RELEASE_TAG)
            else:
                blocker("C7", "tag %s 指向的 main.tex 与当前工作区**不一致**——"
                              "用它归档会让 Zenodo 快照与投稿稿件不符，需重建 tag"
                        % RELEASE_TAG)
    rc, out, _ = git("status", "--porcelain")
    n = len([l for l in out.splitlines() if l.strip()])
    if n:
        warn("C7", "工作区有 %d 项未提交改动（含本轮全部修改）" % n)
    else:
        ok("工作区干净")

# --------------------------------------------------------------------- 汇总
print()
print("=" * 100)
print("汇总")
print("=" * 100)
print("  阻塞项 (BLOCK): %d" % len(BLOCKERS))
print("  警告   (WARN ): %d" % len(WARNINGS))
print("  提示   (note ): %d" % len(NOTES))
if BLOCKERS:
    print("\n  必须解决:")
    for cid, msg in BLOCKERS:
        print("    - [%s] %s" % (cid, msg))
if WARNINGS:
    print("\n  建议解决:")
    for cid, msg in WARNINGS:
        print("    - [%s] %s" % (cid, msg))

if "--json" in sys.argv:
    out = MF / "submission_readiness.json"
    out.write_text(json.dumps({
        "blockers": [{"check": c, "message": m} for c, m in BLOCKERS],
        "warnings": [{"check": c, "message": m} for c, m in WARNINGS],
        "notes": NOTES,
        "word_count_body": n_body,
        "word_count_all": n_all,
        "frontiers_limit": FRONTIERS_LIMIT,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n  wrote %s" % out)

sys.exit(1 if BLOCKERS else 0)
