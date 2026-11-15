#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_cn_prose.py — 中文稿散文完整性检查
================================================================================
针对本次大量插入的中文段落, 检查:
  1. 相邻重复词/短语 (如 "trial 内trial 内", "的的", "了了")
  2. 未闭合的 LaTeX 环境 / 花括号配平
  3. 孤立 \\noindent\\textit 后缺正文
  4. 空小节 (标题后直接跟另一个标题)
  5. 段落内重复整句
"""
import io, os, re, sys

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"
bad_total = 0

for fn in ("main_Chinese.tex", "main_CJTER.tex"):
    t = io.open(os.path.join(D, fn), encoding="utf-8", newline="").read()
    body = t.split("\\begin{thebibliography}")[0]
    print("=" * 88)
    print(fn)
    print("=" * 88)
    issues = 0

    # 1. 相邻重复
    #    注: "双空格" 在 LaTeX 中与单空格等价, 且表格/代码中大量有意使用, 故不检查。
    DUP = [("trial 内trial 内", "重复短语"), ("的的", "重复字"), ("了了", "重复字"),
           ("是是", "重复字"), ("在在", "重复字"), ("和和", "重复字"),
           ("，。", "空句"), ("。。", "双句号"), ("\u3002\u3002", "双句号")]
    for pat, why in DUP:
        n = body.count(pat)
        if n:
            print("  [!] %-16s x%d  (%s)" % (pat, n, why))
            issues += n

    # 2. 花括号配平 (逐行)
    depth = 0
    for i, ln in enumerate(t.split("\n"), 1):
        # 去掉转义 \{ \}
        s = re.sub(r"\\[{}]", "", ln)
        depth += s.count("{") - s.count("}")
    if depth != 0:
        print("  [!] 花括号不配平, 净差 %d" % depth)
        issues += 1

    # 3. 环境配对
    for env in ("figure", "table", "tabular", "itemize", "enumerate", "abstract", "thebibliography"):
        a = len(re.findall(r"\\begin\{" + env + r"\}", body))
        b = len(re.findall(r"\\end\{" + env + r"\}", body))
        if a != b:
            print("  [!] 环境 %s 不配对: begin=%d end=%d" % (env, a, b))
            issues += 1

    # 4. 空小节 (标题后直接跟**同级或更高级**标题; 跟更低级子标题是合法结构)
    LEVEL = {"section": 0, "subsection": 1, "subsubsection": 2}
    lines = t.split("\n")
    for i, ln in enumerate(lines):
        m = re.match(r"\s*\\(subsection|subsubsection|section)\*?\{", ln)
        if m:
            lv = LEVEL[m.group(1)]
            nxt = [x for x in lines[i + 1:i + 4] if x.strip()]
            if nxt:
                m2 = re.match(r"\s*\\(subsection|subsubsection|section)\*?\{", nxt[0])
                if m2 and LEVEL[m2.group(1)] <= lv:
                    print("  [!] 空小节 @L%d: %s" % (i + 1, ln.strip()))
                    issues += 1

    # 5. 重复整句 (>=15 字, 在同一文件中出现两次以上)
    sents = [s.strip() for s in re.split(r"[。！？]", body) if len(s.strip()) >= 15]
    seen, dup = {}, []
    for s in sents:
        k = re.sub(r"\s+", "", s)
        seen[k] = seen.get(k, 0) + 1
    for k, v in seen.items():
        if v > 1:
            dup.append((k[:60], v))
    if dup:
        for k, v in dup[:6]:
            print("  [!] 重复整句 x%d: %s..." % (v, k))
        issues += len(dup)

    # 6. \noindent\textit 后无内容
    for m in re.finditer(r"\\noindent\\textit\{[^}]*\}\s*$", t, re.M):
        print("  [!] 悬空 \\noindent\\textit @offset %d" % m.start())
        issues += 1

    print("\n  问题合计: %d" % issues)
    print()
    bad_total += issues

print("=" * 88)
print("总问题数: %d" % bad_total)
sys.exit(1 if bad_total else 0)
