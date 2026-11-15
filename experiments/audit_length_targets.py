#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_length_targets.py — 精确定位可压缩项 (修正先前解析错误)
================================================================================
修正要点:
  * Data Availability Statement 实际约 180 词 (先前 1,096 是把它到文档末尾全部算入所致)
  * 逐节精确统计; 单独统计图注 (图注冗长且与正文重复)
"""
import io, os, re

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
t = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()
body = t[t.find("\\begin{document}"):]

def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))

# 1. 图注总篇幅
caps = re.findall(r"\\caption\{(.*?)\n\\label", body, re.S)
cap_total = sum(wc(c) for c in caps)
print("=" * 88)
print("一、图注篇幅 (共 %d 个)" % len(caps))
print("=" * 88)
for n, c in enumerate(caps, 1):
    print("  图注 %d: %4d 词" % (n, wc(c)))
print("  合计 %d 词  (可适度精简, 但需保留关键数字)" % cap_total)

# 2. 逐节精确统计 (只到下一个同级或更高级标题)
def sections(text):
    lines = text.split("\n")
    out = []
    cur = "(front)"
    buf = []
    for ln in lines:
        m = re.match(r"\s*\\(section|subsection|subsubsection)\*?\{([^}]*)\}", ln)
        if m:
            out.append((cur, "\n".join(buf)))
            cur = m.group(2)
            buf = []
        else:
            buf.append(ln)
    out.append((cur, "\n".join(buf)))
    return out

print()
print("=" * 88)
print("二、逐节篇幅 (按下一个标题切分, 精确)")
print("=" * 88)
secs = sections(body)
ranked = sorted(((wc(b), n) for n, b in secs if wc(b) > 250), reverse=True)
for w, n in ranked[:24]:
    print("  %-56s %5d 词" % (n[:56], w))

# 3. 真正的可压缩候选
print()
print("=" * 88)
print("三、可压缩候选 (移入补充材料或精简)")
print("=" * 88)
CAND = [
    ("Reproducibility(方法)", r"\\subsection\{Reproducibility\}"),
    ("Sensitivity Analysis 方法", r"\\subsection\{Sensitivity Analysis: Anthropometric Robustness\}"),
    ("Sensitivity 结果", r"\\subsection\{Sensitivity Analysis: Anthropometric Robustness\}\s*\n(?!.*?方法)"),
    ("GRF 验证方法", r"\\subsection\{GRF Estimation Validation\}"),
    ("GRF 结果", r"\\subsection\{GRF Estimation Against Instrumented Treadmill Reference\}"),
    ("噪声稳健性结果", r"\\subsection\{Markerless-Compatible Kinematic Noise Robustness\}"),
    ("Ablation Design 方法", r"\\subsection\{Ablation Design"),
    ("Statistical Analysis 方法", r"\\subsection\{Statistical Analysis\}"),
    ("Note on Within-Trial Metric", r"\\subsection\{Note on the Within-Trial Agreement Metric\}"),
]
tot_cand = 0
for label, pat in CAND:
    m = re.search(pat, body)
    if not m:
        print("  %-34s (未定位)" % label); continue
    nxt = re.search(r"\\subsection\{|\\section\{", body[m.end():])
    end = m.end() + (nxt.start() if nxt else len(body) - m.end())
    w = wc(body[m.start():end])
    tot_cand += w
    print("  %-34s %5d 词" % (label, w))
print("  %-34s %5d 词" % ("候选合计", tot_cand))

# 4. 总体
print()
print("=" * 88)
print("四、篇幅总账")
print("=" * 88)
cur = wc(t)
print("  当前正文(含图注): %d 词" % cur)
print("  目标            : 12,000 词")
print("  尚需减少        : %d 词" % max(0, cur - 12000))
print("  候选池          : %d 词 (若这些全部移入补充材料可达成)" % tot_cand)
