#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step3_limitations.py — 步骤3: Additional Limitations 减压 (1061 -> ~500 词)
================================================================================
发现的问题:
  * 有两个 "Fifth" 编号错误 (reference 段与 GRF 段都编 Fifth)
  * 大半内容属"验证细节"(可入补充材料), 非"局限"
  * 与讨论其它小节重复 (GRF 命题、池化 RMSE)
做法:
  * 修正编号; 保留全部实质局限
  * 验证细节压缩为结论句 + 指向补充材料
  * GRF 命题合并到一处
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
P = os.path.join(E, "main.tex")
t = io.open(P, encoding="utf-8", newline="").read()

i = t.find("\\subsection{Additional Limitations}")
j = t.find("\\subsection{Ethnicity and Population Mismatch}")
if i < 0 or j < 0:
    print("[FAIL] 小节边界未找到"); sys.exit(1)

OLD_W = len(re.findall(r"[A-Za-z][A-Za-z\-']+", t[i:j]))

NEW = r"""\subsection{Additional Limitations}

Third, this feasibility assessment is retrospective and cross-sectional, providing no information about the pipeline's sensitivity to within-subject change over time or its responsiveness to rehabilitation interventions. Fourth, the Tier~3 comparison is based on a healthy reference subject; the pipeline has not been tested in patients with clinically confirmed strength deficits, and the normative mapping assumes that strength-index scaling is appropriate across heterogeneous clinical populations. Fifth, the pipeline operates on sagittal-plane kinematics from marker-based motion capture, so extension to frontal-plane moments or markerless pose estimation remains to be demonstrated.

\noindent\textit{Provenance and accuracy of the reference.} All accuracy statements here are relative to the AddBiomechanics/OpenSim inverse dynamics reference rather than to an independently established ground truth. We verified that the reference series were extracted without alteration and that both the joint angles and the moment magnitudes are physiologically plausible, and we re-derived the joint kinematics independently from the raw marker trajectories, reproducing the reference knee angle to within 2.21$^{\circ}$ RMSE. That agreement implies an uncertainty of roughly 2--3~N$\cdot$m in the reference knee moment, eight to twelve times smaller than the model errors reported here, so it does not affect the direction of the conclusions; the absolute error values should nonetheless be read as relative to this reference. Inverse dynamics itself was not recomputed, because the distributed dataset omits the OpenSim geometry meshes required to rescale the model for that purpose, so a systematic bias shared by the reference and our pipeline would not be detected. The reference is also a regularised rather than an unregularised least-squares solution, being temporally smoothed and constrained by anthropometric priors (Supplementary Note~S1).

\noindent\textit{The ground reaction force input remains a hypothesis, not a demonstrated cause.} The ablation isolates the incremental contribution of the physical backbone and shows that the learned correction reduces to a global rescaling, but it cannot test the GRF hypothesis directly, because the current implementation does not permit the GRF correction to be disabled in isolation. Until that ablation or a Newtonian centre-of-mass GRF implementation is available, attributing the amplitude problem to the template-driven GRF remains a hypothesis. Two properties of the current implementation make this more than a hypothetical concern: the phase-conditioned waveform variants are unreachable because gait-phase labels are not propagated, so the fallback sinusoid is used throughout; and that fallback is applied to all frames, including swing, where the true vertical GRF is zero by definition. The peak-moment overestimation is therefore at least partly attributable to a known approximation error in the load input rather than to an intrinsic limitation of EMG-free Hill-type modelling, and enabling phase detection to reach the phase-conditioned variants is a prerequisite for follow-up work.

\noindent\textit{Two data-provenance caveats.} First, the anthropometric parameters were taken from values recorded during extraction rather than re-read from b3d metadata. While preparing this manuscript we found that the script producing the AB07 results supplied the AB06 parameters to every subject; the AB07 values reported here were recomputed with AB07's own parameters, which changed its knee moment RMSE from 46.01 to 30.91~N$\cdot$m and its peak-moment overestimation from 103\% to 36\%. The AB06 results could not have been affected, since the hard-coded parameters happened to be correct for that subject. We subsequently re-verified both subjects' anthropometrics against the source headers, where they matched the values used here; two header fields are unreliable (an identical \texttt{age\_years} of 20 for both subjects, and \texttt{male} recorded for AB07 although the subject is female), but neither enters any analysis. Second, per-trial activity labels are complete for both subjects, and the level-ground subsets are thereby confirmed by label rather than inferred from the kinematic proxy: AB06's splits~0 and~1 contain 53 and 57 level-ground walking trials while splits~2--4 contain only ramp and stair trials, and AB07's splits~0 and~1 contain 58 and 54. The per-frame missing-GRF mask was zero throughout for both subjects, so the two were subject to the same mask. Full extraction-fidelity checks are reported in Supplementary Note~S2.

\noindent\textit{One implementation inconsistency, disclosed for completeness.} The correction model was trained on angular velocity and acceleration obtained by numerical differentiation of the raw joint-angle series, whereas at inference the engine derives them from its Kalman-smoothed series. Evaluating the same model on both feature constructions over identical frames gave held-out RMSE values of 21.885 and 21.880~N$\cdot$m, a difference of 0.004~N$\cdot$m. The inconsistency is therefore a code-hygiene issue rather than a source of the errors reported here, consistent with the finding that the kinematic descriptors carry little predictive weight; unifying the two paths remains a required correction in future releases.

"""

t = t[:i] + NEW + t[j:]
io.open(P, "w", encoding="utf-8", newline="").write(t)

NEW_W = len(re.findall(r"[A-Za-z][A-Za-z\-']+", NEW))
print("Additional Limitations: %d -> %d 词  (省 %d)" % (OLD_W, NEW_W, OLD_W - NEW_W))
# 编号检查
nums = re.findall(r"\b(Third|Fourth|Fifth|Sixth|Finally)\b", NEW)
print("编号序列:", nums)
print("两个 Fifth 问题:", "已修正" if nums.count("Fifth") == 1 else "**仍有重复**")
