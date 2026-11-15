#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
restore_lost_content.py — 恢复被我在 step3/step5 误删的两处实质内容
================================================================================
1. 跨 trial 分析段 (1664 字符) —— step5 精简 "Statistical Paradox" 时丢失,
   其中含 fig:fig7_cross 的正文引用与 r=0.383 / 0.344 / bias -20.0 的讨论
2. patoz2021grf 引用 —— step3 精简 "Additional Limitations" 时丢失,
   该文献仍属中文稿 43 条之一, 缺失会造成键集合越界
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()
ok = miss = 0

# ── 1. 恢复跨 trial 段 (放在 Statistical Paradox 的消融段之前) ────────────────
CROSS = (
r"""\noindent\textit{Frame-level versus trial-level utility.} The within-trial ICC(2,1) of 0.144 should not be read as a between-trial reliability: it is computed within each trial and is insensitive to trial-to-trial magnitude differences. Direct between-trial analyses (Figure~\ref{fig:fig7_cross}) showed that the trial-mean moment across all frames exhibited no meaningful correlation with the reference ($r = -0.23$), whereas the trial-mean extensor moment and the trial-peak moment showed modest positive correlations ($r = 0.383$ and $0.344$ respectively, both $p$~$<$~0.001; ICC(2,1) = 0.304 and 0.247), the latter with a large trial-level negative bias of $-$20.0~N$\cdot$m. The pipeline can therefore discriminate coarsely between trials of distinctly different moment magnitude, but should not be used to rank trials within a homogeneous walking session. This pattern, poor within-trial waveform agreement alongside only modest between-trial magnitude correlations, is the signature expected of an EMG-free Hill-type model with amplitude attenuation, and it defines the operational boundary of the tool as temporal screening for gross abnormalities rather than quantitative moment estimation.

""")

anchor = ("The ablation also establishes what the pipeline's accuracy is and is not attributable to.")
if anchor in t:
    t = t.replace(anchor, CROSS + anchor, 1); ok += 1
    print("  [OK] 恢复跨 trial 分析段")
else:
    miss += 1; print("  [未命中] 跨 trial 段锚点")

# ── 2. 恢复 patoz 引用 ────────────────────────────────────────────────────────
OLD = ("Until that ablation or a Newtonian centre-of-mass GRF implementation is available, "
       "attributing the amplitude problem to the template-driven GRF remains a hypothesis.")
NEW = ("A Newtonian centre-of-mass-based GRF estimate achieves substantially lower error in "
       "validation studies ($\\leq$~6.5\\% of body weight, \\citealt{patoz2021grf}) than the 38.7\\% "
       "obtained here, but requires keypoints or centre-of-mass trajectories unavailable for this "
       "dataset. Until that implementation or the isolation ablation is available, attributing the "
       "amplitude problem to the template-driven GRF remains a hypothesis.")
if OLD in t:
    t = t.replace(OLD, NEW, 1); ok += 1
    print("  [OK] 恢复 \\citealt{patoz2021grf}")
else:
    miss += 1; print("  [未命中] patoz 锚点")

io.open(P, "w", encoding="utf-8", newline="").write(t)
t2 = io.open(P, encoding="utf-8", newline="").read()
def wc(x): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", x))
print("\n命中 %d, 未命中 %d" % (ok, miss))
print("  patoz2021grf: %d 次" % len(re.findall("patoz2021grf", t2)))
print("  fig:fig7_cross: %d 次 (label 1 + 正文 %d)"
      % (len(re.findall(re.escape("fig:fig7_cross"), t2)),
         len(re.findall(re.escape("fig:fig7_cross"), t2)) - 1))
print("  全文 %d 词" % wc(t2))
sys.exit(1 if miss else 0)
