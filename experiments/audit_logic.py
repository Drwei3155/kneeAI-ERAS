#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_logic.py — 逻辑与理论依据审核
================================================================================
  (1) 让步/局限类表述的重复次数 (冗余审核)
  (2) 引言的理论链: 是否解释了"为何无 EMG 可能不足"的理论依据
  (3) 关键论断的引用支撑
  (4) 摘要-正文-结论 的数字一致性抽检
"""
import io, os, re, sys
from collections import Counter

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
t = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()
body = t[t.find("\\begin{document}"):]

print("=" * 96)
print("一、让步/局限类表述的重复次数")
print("=" * 96)
CONCESSIONS = {
    "not a validation / internal-consistency only": r"internal[- ]consistency",
    "not comparable to isokinetic deficits": r"not (be )?compar\w+ (directly )?(with|to).{0,40}(isokinetic|deficit)|cannot be compared",
    "pooled RMSE misleading": r"pooled RMSE.{0,40}(misleading|not.{0,20}(sufficient|suitable))",
    "untested hypothesis (GRF)": r"(remains? (an? )?untested|hypothesis|not demonstrated)",
    "no independent ID / reference inherited": r"not (independently )?(recomputed|re-implement)|inherited",
    "cannot be compared / different task": r"different task|not directly comparable",
    "exploratory / should not be used clinically": r"explorator|should not be used for individual",
    "single subject / generalisability": r"single subject|one subject|n\s*=\s*2|two subjects",
    "retrospective cross-sectional": r"retrospective|cross-sectional",
    "no markerless validation": r"not validated on (actual )?markerless|no markerless",
}
for label, pat in CONCESSIONS.items():
    n = len(re.findall(pat, body, re.I))
    flag = "  <-- 重复偏多" if n >= 5 else ""
    print("  %-46s x%-3d%s" % (label, n, flag))

print()
print("=" * 96)
print("二、引言的理论链审核")
print("=" * 96)
intro = body[body.find("\\section{Introduction}"):body.find("\\section{Materials")]
# 检验是否解释了无 EMG 的理论障碍
THEORY = {
    "肌肉冗余/欠定 (muscle redundancy/indeterminacy)": r"redundan|indetermin|underdetermin|non-?unique",
    "激活信息缺失 (activation not measured)": r"without (measured )?(EMG|activation)|activation (is|was) not|no activation",
    "GRF 未测 (GRF not measured)": r"ground reaction force.{0,60}(not|without|absen)|without.{0,30}(force plate|GRF)",
    "静态优化/共收缩 (static optimisation / co-contraction)": r"static optimi|co-?contraction|antagonist",
    "Hill 模型本身需要激活输入": r"Hill.{0,80}activation|activation dynamics",
    "明确的贡献陈述": r"we (address|propose|present|report|show|characterise)",
    "明确的假设陈述": r"hypothes",
}
for label, pat in THEORY.items():
    hits = re.findall(pat, intro, re.I)
    print("  %-46s %s" % (label, ("出现 %d 次" % len(hits)) if hits else "**未见**"))

print()
print("  引言段落结构:")
for i, p in enumerate([x for x in intro.split("\n\n") if len(x) > 80], 1):
    w = len(re.findall(r"[A-Za-z][A-Za-z\-']+", p))
    print("    段%d (%3d 词): %s..." % (i, w, re.sub(r"\s+", " ", p)[:110]))

print()
print("=" * 96)
print("三、讨论小节篇幅 (定位失衡)")
print("=" * 96)
disc = body[body.find("\\section{Discussion}"):body.find("\\section*{Conclusion}")]
parts = re.split(r"\\subsection\{([^}]*)\}", disc)
print("  %-50s %6s" % ("小节", "词数"))
if parts[0].strip():
    print("  %-50s %6d" % ("(讨论开篇)", len(re.findall(r"[A-Za-z][A-Za-z\-']+", parts[0]))))
for i in range(1, len(parts), 2):
    w = len(re.findall(r"[A-Za-z][A-Za-z\-']+", parts[i + 1]))
    bar = "#" * int(w / 40)
    print("  %-50s %6d  %s" % (parts[i][:50], w, bar))

print()
print("=" * 96)
print("四、局限类内容总量")
print("=" * 96)
lim_pats = [r"\\subsection\{Additional Limitations\}", r"\\subsection\{Statistical Paradox"]
blocks = {}
for lp in lim_pats:
    m = re.search(lp, disc)
    if m:
        nxt = re.search(r"\\subsection\{", disc[m.end():])
        end = m.end() + (nxt.start() if nxt else len(disc) - m.end())
        blocks[re.search(r"\{([^}]*)\}", lp).group(1)] = disc[m.start():end]
for k, v in blocks.items():
    print("  %-40s %5d 词" % (k, len(re.findall(r"[A-Za-z][A-Za-z\-']+", v))))
extra = len(re.findall(r"untested|not demonstrated|remains? (a|an) hypothesis|we did not", body, re.I))
print("  %-40s %5d 处" % ("'未验证/未做' 类表述", extra))
