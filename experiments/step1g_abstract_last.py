#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""step1g_abstract_last.py — 摘要最后 5 词"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

REPL = [
("Deriving joint moments from kinematics alone is mechanically indeterminate: the sagittal moment "
 "balance admits many muscle force distributions, and the two established additional information "
 "sources, measured ground reaction force and muscle activation, are both absent here.",
 "Deriving joint moments from kinematics alone is mechanically indeterminate: the sagittal moment "
 "balance admits many muscle force distributions, and its two established additional information "
 "sources, measured ground reaction force and muscle activation, are both absent here."),
("Corrected within-trial agreement stayed poor (ICC(2,1)~=~0.144; $r$~=~0.226), and correction merely "
 "reversed the peak-moment error from an 87\\% overestimation to a 26.4\\% underestimation.",
 "Corrected within-trial agreement stayed poor (ICC(2,1)~=~0.144; $r$~=~0.226), and correction merely "
 "reversed the peak-moment error from +87\\% to $-$26.4\\%."),
("Reference data came from two AddBiomechanics subjects, AB06 (male, 74.8~kg, 1.80~m) and AB07 "
 "(female, 55~kg, 1.65~m). A Hill-type model estimated knee moments from marker-derived kinematics "
 "without EMG or force plates, augmented by a gradient boosting machine residual correction trained on "
 "AB06 splits~2--4 and tested on held-out splits~0--1 (97 trials); transfer applied it unchanged to "
 "AB07 (95 trials). Ablation isolated what it computes.",
 "Reference data came from two AddBiomechanics subjects, AB06 (male, 74.8~kg, 1.80~m) and AB07 "
 "(female, 55~kg, 1.65~m). A Hill-type model estimated knee moments from marker-derived kinematics "
 "without EMG or force plates, augmented by a gradient boosting machine residual correction trained on "
 "AB06 splits~2--4 and tested on held-out splits~0--1 (97 trials); transfer applied it unchanged to "
 "AB07 (95 trials)."),
]
ok = miss = 0
for old, new in REPL:
    if old in t:
        t = t.replace(old, new, 1); ok += 1
    else:
        miss += 1; print("  [未命中] %s..." % old[:60])
io.open(P, "w", encoding="utf-8", newline="").write(t)

def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))
ab = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", t, re.S).group(1)
tot = 0
for lbl in ("Background", "Objective", "Methods", "Results", "Conclusion"):
    m = re.search(r"\\textbf\{" + lbl + r":\}(.*?)(?=\\textbf\{|\\tiny)", ab, re.S)
    if m:
        w = wc(m.group(1)); tot += w
        print("  %-12s %4d 词" % (lbl, w))
print("  %-12s %4d 词  (限制 350)  %s" % ("正文合计", tot, "OK" if tot <= 350 else "超 %d" % (tot - 350)))
print("  命中 %d/%d" % (ok, len(REPL)))
sys.exit(0 if tot <= 350 and not miss else 1)
