#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step2_intro_theory.py — 步骤2: 引言理论链扩充 + 重写段5
================================================================================
现状: 段4 末尾已有"EMG 解决冗余"的一句, 但无引用、未展开 GRF 与幅值局限。
做法: 在该句处扩充为完整理论链 (不另插段, 保持 5 段结构)。
新增引用 (DOI 均已 Crossref 核实):
  crowninshield1981physiologically, erdemir2007model, degroote2016indeterminate,
  sartori2014hybrid, tanghe2019probabilistic, imaninejad2020capacity, kim2009assessment
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()
ok = 0

# ── 1. 扩充理论链 (替换段4 末句) ─────────────────────────────────────────────
OLD = ("This distinction matters: EMG-driven Hill-type models achieve high accuracy because measured "
       "activation resolves the muscle redundancy problem and sets absolute force magnitude "
       "\\citep{lloyd2003emg, sartori2012emg}, whereas a formulation that omits EMG must infer that "
       "magnitude indirectly.")

NEW = (
"Estimating joint moments from kinematics alone is, more precisely, an indeterminate problem: a "
"single sagittal moment-balance equation cannot uniquely determine the forces of the muscles "
"crossing the knee \\citep{crowninshield1981physiologically, erdemir2007model, "
"degroote2016indeterminate}. Resolving it requires information beyond the joint kinematics, and two "
"such sources have been established. The first is measured external load: inverse dynamics requires "
"a skeletal model, kinematics and measured ground reaction forces and moments, and when the latter "
"are withheld, purpose-built kinematic estimators still incur errors corresponding to roughly "
"6--18\\% of the joint-torque range \\citep{tanghe2019probabilistic}. The second is measured muscle "
"activation: adding electromyography-derived excitations to static optimisation substantially "
"improves joint-moment tracking accuracy, because the activation measurement supplies what the "
"optimisation criterion cannot \\citep{sartori2014hybrid}. EMG-driven Hill-type models therefore "
"achieve high accuracy \\citep{lloyd2003emg, sartori2012emg}, whereas a formulation that omits both "
"sources can fall back only on the optimisation criterion itself, on static "
"physiological-cross-sectional-area weighting, or on an empirical load template. Each fallback has "
"a known signature. Optimisation-only solutions are relatively insensitive to subject and trial and "
"carry task-dependent amplitude error, performing acceptably in cyclic level walking but "
"substantially worse in non-cyclic or high-load tasks \\citep{imaninejad2020capacity, "
"kim2009assessment}. Anatomical weighting cannot separate the knee-flexor contributions of the "
"gastrocnemius and hamstrings. A fixed load template carries no trial-specific timing. The error in "
"an EMG-free, force-plate-free pipeline is thus not primarily an engineering shortfall to be "
"corrected away, but the expected consequence of missing information. Recent markerless systems "
"reach useful accuracy by supplying that information through physics-based simulation and "
"laboratory-trained priors rather than by removing the need for it "
"\\citep{uhlrich2023opencap, gilon2026opencapmonocular}. What remains unquantified is where the "
"resulting boundary lies for a formulation that deliberately omits both sources, and what a learned "
"correction can and cannot do about it."
)

if OLD in t:
    t = t.replace(OLD, NEW, 1); ok += 1
    print("[OK] 理论链已扩充")
else:
    print("[FAIL] 理论链锚点未匹配"); sys.exit(1)

# ── 2. 重写段5 ───────────────────────────────────────────────────────────────
i = t.find("We address this gap with a three-tier feasibility assessment of the BiomechEngine pipeline")
j = t.find("\\section{Materials and Methods}")
if i < 0 or j < 0:
    print("[FAIL] 段5 边界未找到"); sys.exit(1)
while j > i and t[j - 1] in "\r\n":
    j -= 1

NEW5 = (
"We address this question with a three-tier assessment of the BiomechEngine pipeline, a lightweight, "
"Hill-type framework that estimates knee joint moments from kinematic input alone, pairing each "
"result with a mechanistic account of the underlying limitation. We tested three hypotheses: "
"(1)~kinematic processing preserves input joint-angle fidelity; (2)~learned residual correction "
"recovers agreement between estimated and inverse-dynamics torque waveforms; and (3)~the learned "
"correction transfers to a second subject without retraining. A fourth, consistency-level analysis "
"mapped derived strength indices against a population normative database. These are stated as "
"capability claims because that is how such pipelines are ordinarily evaluated; the contribution of "
"this work, however, is not the confirmation of any of them but the mechanistic explanation of why "
"the second and third fail and the resulting quantitative boundary. Using an open-access benchmark "
"dataset from AddBiomechanics \\citep{werling2023addbiomechanics}, with primary evaluation on subject "
"AB06 and cross-subject assessment on subject AB07, we show that the learned correction collapses to "
"a single subject-specific rescaling of the physical model's output, that this collapse accounts for "
"both the apparent accuracy gain and the failure to transfer, and that the resulting minimal "
"detectable change exceeds the strength deficits the tool was intended to track. These findings "
"delineate what a kinematic-only formulation can support and identify subject-specific load "
"calibration, rather than a more expressive correction model, as the prerequisite for clinical use."
)

t = t[:i] + NEW5 + t[j:]
ok += 1
print("[OK] 段5 已重写")

io.open(P, "w", encoding="utf-8", newline="").write(t)

def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))
intro = t[t.find("\\section{Introduction}"):t.find("\\section{Materials and Methods}")]
paras = [p for p in re.split(r"\r?\n\r?\n", intro) if len(p.strip()) > 60]
print("\n引言结构 (%d 段, 合计 %d 词  [原 994 词]):" % (len(paras), wc(intro)))
for n, p in enumerate(paras, 1):
    print("  段%d (%3d 词): %s..." % (n, wc(p), re.sub(r"\s+", " ", p.strip())[:88]))
# 新增引用检查
print()
for k in ("crowninshield1981physiologically", "erdemir2007model", "degroote2016indeterminate",
          "sartori2014hybrid", "tanghe2019probabilistic", "imaninejad2020capacity", "kim2009assessment"):
    print("  \\cite{%s}: %s" % (k, "已引用" if k in intro else "**未在引言出现**"))
