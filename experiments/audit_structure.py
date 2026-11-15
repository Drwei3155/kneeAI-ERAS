#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_structure.py — 论文结构性审核
================================================================================
输出:
  (1) 各节字数分布 (审查篇幅失衡)
  (2) 摘要各部分字数
  (3) 段落数 / 平均段长
  (4) 假设-结果-结论 的对应关系骨架
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

# 去掉导言区
body_start = t.find("\\begin{document}")
body = t[body_start:]
# 去掉表格/图环境内容以便统计正文
def wc(s):
    return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))

lines = body.split("\n")
cur = "(front matter)"
sections = []
buf = []
for ln in lines:
    m = re.match(r"\s*\\(section|subsection|subsubsection)\*?\{([^}]*)\}", ln)
    if m:
        sections.append((cur, "\n".join(buf)))
        cur = ("  " * ({"section": 0, "subsection": 1, "subsubsection": 2}[m.group(1)])) + m.group(2)
        buf = []
    else:
        buf.append(ln)
sections.append((cur, "\n".join(buf)))

print("=" * 96)
print("一、各节篇幅分布")
print("=" * 96)
print("  %-58s %8s %8s %6s" % ("章节", "词数", "占比", "段落"))
tot = sum(wc(b) for _, b in sections)
for name, b in sections:
    w = wc(b)
    paras = len([p for p in b.split("\n\n") if p.strip()])
    bar = "#" * int(40 * w / max(tot, 1))
    print("  %-58s %8d %7.1f%% %6d  %s" % (name[:58], w, 100 * w / max(tot, 1), paras, bar))
print("  %-58s %8d" % ("合计", tot))

print()
print("=" * 96)
print("二、摘要各部分篇幅")
print("=" * 96)
ab = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", t, re.S)
if ab:
    a = ab.group(1)
    for label in ("Background", "Objective", "Methods", "Results", "Conclusion"):
        m = re.search(r"\\textbf\{%s:?\}(.*?)(?=\\\\?textbf\{|\\vspace|\\noindent\\textbf\{Keywords|$)" % label, a, re.S)
        if m:
            print("  %-12s %5d 词" % (label, wc(m.group(1))))
    print("  %-12s %5d 词" % ("摘要合计", wc(a)))

print()
print("=" * 96)
print("三、假设 vs 结果 vs 结论 的对应")
print("=" * 96)
# 找假设
for m in re.finditer(r"We hypothesised that:(.*?)(?=\n\n|Specifically)", t, re.S):
    print("  假设(引言):")
    for h in re.findall(r"\((\d)\)\s*([^;]+)", m.group(1)):
        print("     (%s) %s" % (h[0], re.sub(r"\s+", " ", h[1]).strip()[:150]))
# 找 tier 结果小节
print()
print("  结果小节:")
for m in re.finditer(r"\\subsection\{(Tier[^}]*|Ablation[^}]*|Does the correction[^}]*)\}", t):
    print("     %s" % m.group(1))
print()
print("  讨论小节:")
for m in re.finditer(r"\\subsection\{([^}]*)\}", t[t.find("\\section{Discussion}"):]):
    print("     %s" % m.group(1))

print()
print("=" * 96)
print("四、篇幅失衡提示")
print("=" * 96)
for name, b in sections:
    w = wc(b)
    if w > 0.12 * tot:
        print("  [偏长] %-50s %5d 词 (%.1f%%)" % (name[:50], w, 100 * w / tot))
    if w < 0.005 * tot and name != "(front matter)":
        print("  [偏短] %-50s %5d 词" % (name[:50], w))
