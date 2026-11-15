#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step1_title_abstract.py — 步骤1a: 标题与摘要重写 (贡献前置)
================================================================================
稳健做法: 用代码块边界 (标记位置) 而非长字符串匹配, 避免 CRLF/转义差异。
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()
orig = t
rep = 0

def cut(t, start_marker, end_marker, keep_start=False):
    """返回 (start_idx, end_idx) —— 待替换区间"""
    i = t.find(start_marker)
    if i < 0:
        return None, None
    j = t.find(end_marker, i + len(start_marker))
    if j < 0:
        return None, None
    if not keep_start:
        i2 = i
    else:
        i2 = i + len(start_marker)
    return i2, j

# ── 1. 标题 ──────────────────────────────────────────────────────────────────
OLD_T = ("\\title{A Lightweight Hill-Type Pipeline for Knee Joint Moment Estimation from Joint "
         "Kinematics: A Multi-Level Feasibility Study Using Benchmark Motion Capture Data}")
NEW_T = ("\\title{Operating Boundaries of EMG-Free Knee Moment Estimation from Joint Kinematics: "
         "A Mechanistic Analysis of Why Residual Correction Fails to Transfer}")
if OLD_T in t:
    t = t.replace(OLD_T, NEW_T, 1); rep += 1
else:
    print("[警告] 标题未匹配, 尝试正则")
    t2 = re.sub(r"\\title\{[^}]*Feasibility Study[^}]*\}", NEW_T, t, count=1)
    if t2 != t:
        t = t2; rep += 1
    else:
        print("[FAIL] 标题替换失败")

# ── 2. Background ────────────────────────────────────────────────────────────
i, j = cut(t, "\\textbf{Background:}", "\\textbf{Objective:}")
if i is not None:
    NEW_BG = ("\\textbf{Background:}\r\n"
      "Knee muscle strength assessment is essential for monitoring postoperative recovery after total "
      "knee arthroplasty (TKA) and anterior cruciate ligament reconstruction (ACLR) "
      "\\citep{ryan2024ajrr, kurtz2007projections, mizner2005quadriceps}, but the gold-standard methods "
      "require laboratory equipment and expertise unavailable in most clinical settings "
      "\\citep{dvir2004isokinetics, drouin2004reliability, moissenet2014three}. A lightweight "
      "kinematic-to-strength pipeline could broaden access. Joint moment estimation from kinematics alone "
      "is, however, mechanically indeterminate: the sagittal moment balance admits many muscle force "
      "distributions, and the two established sources of additional information, measured ground reaction "
      "force and measured muscle activation, are both absent in an EMG-free, force-plate-free "
      "configuration. Whether such a pipeline can nevertheless recover clinically usable moments, and "
      "mechanistically why it might not, has not been established.\r\n\r\n")
    t = t[:i] + NEW_BG + t[j:]; rep += 1
else:
    print("[FAIL] Background 块边界未找到")

# ── 3. Objective ─────────────────────────────────────────────────────────────
i, j = cut(t, "\\textbf{Objective:}", "\\textbf{Methods:}")
if i is not None:
    NEW_OBJ = ("\\textbf{Objective:}\r\n"
      "To determine whether, and mechanistically why, an EMG-free Hill-type pipeline (BiomechEngine) can "
      "estimate knee joint moments from kinematic input alone. Three hypotheses were tested across three "
      "validation levels: (1) kinematic processing preserves input joint-angle fidelity; (2) learned "
      "residual correction recovers agreement with inverse dynamics; and (3) the learned correction "
      "transfers to a second subject without retraining. For each hypothesis that failed, a mechanistic "
      "account was then developed. A fourth, consistency-level analysis mapped derived strength indices "
      "against a population normative database.\r\n\r\n")
    t = t[:i] + NEW_OBJ + t[j:]; rep += 1
else:
    print("[FAIL] Objective 块边界未找到")

# ── 4. Results (重组) ────────────────────────────────────────────────────────
i, j = cut(t, "\\textbf{Results:}", "\\textbf{Conclusion:}")
if i is not None:
    NEW_R = ("\\textbf{Results:}\r\n"
      "Kinematic processing preserved input fidelity (knee RMSE = 0.082~$\\pm$~0.096$^{\\circ}$, "
      "ICC~$\\approx$~1.000), and the physical model's output supplied a real and measurable share of "
      "accuracy: permuting it raised held-out RMSE by 36.91~N$\\cdot$m, 7.2 times the contribution of the "
      "strongest single kinematic feature, and removing it entirely cost 21.0\\%. The learned correction, "
      "however, earned almost none of its apparent benefit. On AB06 the GBM-corrected pipeline reached a "
      "trial-level torque RMSE of 26.78~$\\pm$~7.38~N$\\cdot$m (pooled frame-level RMSE = "
      "24.53~N$\\cdot$m; 49.7\\% below the 53.22~N$\\cdot$m uncorrected baseline), yet within-trial "
      "waveform agreement remained poor (ICC(2,1) = 0.144~$\\pm$~0.151; frame-level $r$ = "
      "0.226~$\\pm$~0.208), and the direction of peak-moment error merely reversed, from an 87\\% "
      "overestimation (142.3 vs.\\ 75.9~N$\\cdot$m) to a 26.4\\% underestimation (55.9 vs.\\ "
      "75.9~N$\\cdot$m). A feature ablation identified why: the correction reduces to a single global "
      "rescaling of the physical model's output, since a two-parameter linear model on that output alone "
      "matched the full 15-feature non-linear model to within 0.2\\% (RMSE 22.00 vs.\\ 21.96~N$\\cdot$m). "
      "Pooled RMSE is consequently an unreliable index in this setting: a constant predictor returning the "
      "reference mean, and carrying no waveform information, achieved a lower pooled RMSE than every "
      "fitted model (21.75~N$\\cdot$m). Because a fixed rescaling is a property of the subject and "
      "recording session rather than of the instantaneous gait state, it should not adapt to a new "
      "individual, and it did not: applied unchanged to a second subject (AB07), it lowered pooled RMSE "
      "from 30.91 to 19.51~N$\\cdot$m while driving within-trial ICC(2,1) to $-$0.046 and reversing the "
      "sign of both $r$ and the per-trial slope. On AB07 with the physical model only, neither waveform "
      "nor amplitude was reproduced (ICC(2,1) = 0.055; $r$ = 0.081), and the peak-moment overestimation "
      "was subject-dependent (36\\% vs.\\ 87\\%). The pipeline's own repeatability, expressed as a "
      "minimal detectable change of 20.4~N$\\cdot$m (26.9\\% of the mean trial-peak moment), currently "
      "exceeds the 20--40\\% strength deficits reported after TKA and ACLR, so individual longitudinal "
      "monitoring is not supported at this stage. Derived strength indices were internally consistent "
      "with the normative database but rest on a calibrated anchor, so they constitute a face-validity "
      "rather than an independent accuracy check.\r\n\r\n")
    t = t[:i] + NEW_R + t[j:]; rep += 1
else:
    print("[FAIL] Results 块边界未找到")

# ── 5. Conclusion (压缩) ─────────────────────────────────────────────────────
i, j = cut(t, "\\textbf{Conclusion:}", "\\tiny")
if i is not None:
    NEW_C = ("\\textbf{Conclusion:}\r\n"
      "An EMG-free Hill-type pipeline preserves kinematic input (knee RMSE = 0.082$^{\\circ}$) and derives "
      "a real but bounded share of its accuracy from the physical model (21.0\\% of the RMSE reduction), "
      "yet it reproduces neither the knee moment waveform nor its absolute amplitude: within-trial "
      "ICC(2,1) was 0.144 and 0.055 in the two subjects, and residual correction only exchanged an 87\\% "
      "peak-moment overestimation for a 26.4\\% underestimation while compressing dynamic range. The "
      "reason is mechanistic rather than incidental. The correction collapses to a single global rescaling "
      "of the physical model's output, matched to within 0.2\\% by a two-parameter linear model, and a "
      "fixed rescaling is a property of the subject and session rather than of the gait state; this is "
      "precisely why it cannot transfer, and why pooled RMSE, which such a rescaling lowers, is a "
      "misleading index here. The near-zero correlation between estimated and measured vertical ground "
      "reaction force ($r$ = 0.016) suggests, as an untested hypothesis, that the missing trial-specific "
      "load information is what leaves the physical amplitude unconstrained. The resulting operating "
      "boundary is quantitative: a minimal detectable change of 20.4~N$\\cdot$m (26.9\\% of the mean "
      "trial-peak moment) exceeds the 20--40\\% deficits reported clinically, so this configuration "
      "supports population-level screening at most, and individual monitoring requires subject-specific "
      "load calibration rather than a larger correction model.\r\n\r\n")
    t = t[:i] + NEW_C + t[j:]; rep += 1
else:
    print("[FAIL] Conclusion 块边界未找到")

# ── 6. 关键词 ────────────────────────────────────────────────────────────────
OLD_KW = ("knee rehabilitation; muscle strength assessment; Hill-type musculoskeletal model; inverse "
          "dynamics; normative database; markerless motion capture; proof-of-concept; biomechanical pipeline")
NEW_KW = ("knee rehabilitation; muscle strength assessment; Hill-type musculoskeletal model; inverse "
          "dynamics; musculoskeletal indeterminacy; normative database; markerless motion capture; "
          "subject-specific calibration")
if OLD_KW in t:
    t = t.replace(OLD_KW, NEW_KW, 1); rep += 1
else:
    print("[警告] 关键词未匹配")

io.open(P, "w", encoding="utf-8", newline="").write(t)
print("完成 %d 处替换 (共 6 项)" % rep)
print("字符数: %d -> %d (%+d)" % (len(orig), len(t), len(t) - len(orig)))
sys.exit(0 if rep >= 5 else 1)
