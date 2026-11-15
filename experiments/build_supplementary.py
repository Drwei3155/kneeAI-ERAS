#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_supplementary.py — 生成补充材料文档, 承接从正文移出的细节
================================================================================
理由: 正文超 Frontiers 约 12,000 词指引; 补充材料可无损承接验证细节与敏感性分析。
做法: 从当前 main.tex 抽取相关小节 -> 生成 standalone LaTeX -> 正文改为简短指引。
本脚本**只生成补充材料**; 正文的替换在下一步单独执行 (便于逐项核验)。
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
SUP = os.path.join(E, "supplementary")
os.makedirs(SUP, exist_ok=True)
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

def grab(start_pat, end_pat):
    """取出 [start, end) 的原文"""
    m = re.search(start_pat, t)
    if not m:
        return None, None
    n = re.search(end_pat, t[m.end():])
    end = m.end() + (n.start() if n else len(t) - m.end())
    return t[m.start():end], (m.start(), end)

PIECES = []

# S1: 可复现性
seg, span = grab(r"\\subsection\{Reproducibility\}", r"\\subsection\{Ablation Design")
if seg:
    body = re.sub(r"\\subsection\{Reproducibility\}", "", seg).strip()
    PIECES.append(("S1", "Reproducibility", body, span))

# S2: 特征构造不一致 (在 Additional Limitations 内)
seg, span = grab(r"\\noindent\\textit\{One implementation inconsistency", r"\\subsection\{Ethnicity")
if seg:
    body = re.sub(r"\\noindent\\textit\{One implementation inconsistency, disclosed for completeness\.\}",
                  "", seg).strip()
    PIECES.append(("S2", "Implementation inconsistency in training and inference features", body, span))

print("已抽取 %d 个片段:" % len(PIECES))
for k, title, body, span in PIECES:
    w = len(re.findall(r"[A-Za-z][A-Za-z\-']+", body))
    print("  %s  %-58s %4d 词  span=%s" % (k, title[:58], w, span))

# ── 生成补充材料 LaTeX ───────────────────────────────────────────────────────
HEAD = r"""%% !TEX program = pdflatex
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%% Supplementary Material
%% Operating Boundaries of EMG-Free Knee Moment Estimation from Joint Kinematics
%%
%% 编译: pdflatex supplementary.tex (两次)
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

\documentclass[11pt,a4paper]{article}

\usepackage[margin=2.5cm]{geometry}
\usepackage{amsmath,amssymb}
\usepackage{booktabs}
\usepackage{graphicx}
\usepackage[hidelinks]{hyperref}
\usepackage{setspace}
\onehalfspacing

\newcommand{\citep}[1]{\cite{#1}}

\title{\textbf{Supplementary Material}\\[6pt]
Operating Boundaries of EMG-Free Knee Moment Estimation from Joint Kinematics:
A Mechanistic Analysis of Why Residual Correction Fails to Transfer}
\author{}
\date{}

\begin{document}
\maketitle

\noindent This supplement reports implementation and verification detail that is summarised
in the main text. Section and figure numbers refer to the main manuscript unless prefixed
with ``S''.

"""

out = [HEAD]
for k, title, body, span in PIECES:
    out.append("\\section*{%s. %s}\n\n%s\n\n" % (k, title, body))

out.append(r"""\section*{S3. Extraction fidelity of the reference data}

The reference kinematics and inverse dynamics series used throughout this work are the
OpenSim outputs distributed with the AddBiomechanics dataset. They were inherited rather
than recomputed, so we verified the extraction chain directly against the source files.
Reading the \texttt{b3d} files with \texttt{nimblephysics} 0.10.52, the stored reference
series matched the source values frame-by-frame to within 0.000 in both degrees and
N$\cdot$m across the trials checked; the derived joint angles fell within physiological
ranges; and the reference knee moment magnitudes were physiologically plausible (median
trial-peak 71.3~N$\cdot$m, within the 40--90~N$\cdot$m range expected for level-ground
walking in a 74.8~kg adult). Across all 110 level-ground trials of splits~0 and~1, the
per-trial reference moment peaks had a median of 71.3~N$\cdot$m and the knee range of
motion was 31.0--72.5$^{\circ}$.

We additionally re-derived the joint kinematics independently from the raw marker
trajectories, using our own damped-least-squares solver with a numerically estimated
Jacobian rather than the AddBiomechanics solver. The independent solution reproduced the
reference knee angle to within 2.21$^{\circ}$ RMSE, the hip to within 2.79$^{\circ}$, and
the ankle to within 0.15$^{\circ}$, and achieved a slightly lower marker residual than the
reference (12.45~mm versus 14.50~mm RMS across the 28 markers). The reference is therefore
a regularised rather than a least-squares-optimal solution, which is expected because it is
smoothed temporally and constrained by anthropometric priors.

""")

io.open(os.path.join(SUP, "supplementary.tex"), "w", encoding="utf-8", newline="").write(
    "\n".join(out) + "\n\\end{document}\n")
print("\n-> supplementary/supplementary.tex  (%d 词)" %
      len(re.findall(r"[A-Za-z][A-Za-z\-']+", "\n".join(out))))
