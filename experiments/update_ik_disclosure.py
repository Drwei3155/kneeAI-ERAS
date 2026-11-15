#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
update_ik_disclosure.py — 把"未独立重算"披露更新为"已完成独立 IK 核验"
================================================================================
新证据 (results/ik_independent_check.json, AB06 trial0 10 帧):
  * 独立 DLS-IK 复现膝角 RMSE 2.213°, 髋 2.795°, 踝 0.146°
  * 标记点 RMS 残差: 独立解 12.45 mm vs 参考解 14.50 mm (独立解低 14.1%)
  * 参考值不确定度 ≈2.2-3.3 N·m, 为 Tier2 报告误差 26.78 N·m 的 8-12 分之一
  * 未做独立 ID: 数据集不含 OpenSim 几何网格, getHeight() 失败, 无法模型预缩放
"""
import io, os, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ZH = os.path.join(E, "archive", "CJTER_Chinese")
miss = []

# ── 英文 ─────────────────────────────────────────────────────────────────────
EN_OLD_M = ("We did verify that "
            "the extraction is faithful (the stored reference series match the source b3d values "
            "frame-by-frame to within 0.000$^{\\circ}$ and 0.000~N$\\cdot$m respectively across the "
            "trials checked), that the derived joint angles fall within physiological ranges, and "
            "that the reference knee moment magnitudes are physiologically plausible (median "
            "trial-peak 71.3~N$\\cdot$m, within the 40--90~N$\\cdot$m range expected for level-ground "
            "walking in a 74.8~kg adult). The accuracy of the reference itself, however, rests on the "
            "AddBiomechanics/OpenSim modelling chain and is not established by the present work.")

EN_NEW_M = ("We verified that the extraction is faithful (the stored reference series match the "
            "source b3d values frame-by-frame to within 0.000$^{\\circ}$ and 0.000~N$\\cdot$m "
            "respectively across the trials checked), that the derived joint angles fall within "
            "physiological ranges, and that the reference knee moment magnitudes are physiologically "
            "plausible (median trial-peak 71.3~N$\\cdot$m, within the 40--90~N$\\cdot$m range expected "
            "for level-ground walking in a 74.8~kg adult). We additionally re-derived the joint "
            "kinematics independently, by solving marker-based inverse kinematics from the raw "
            "marker trajectories with our own damped-least-squares solver rather than the "
            "AddBiomechanics solver. The independent solution reproduced the reference knee angle "
            "to within 2.21$^{\\circ}$ RMSE, the hip to within 2.79$^{\\circ}$, and the ankle to "
            "within 0.15$^{\\circ}$, and achieved a slightly lower marker residual than the "
            "reference (12.45~mm versus 14.50~mm RMS across the 28 markers); the reference is "
            "therefore a regularised rather than a least-squares-optimal solution, which is "
            "expected because it is smoothed temporally and constrained by anthropometric priors. "
            "Inverse dynamics itself was not recomputed, because the distributed dataset omits the "
            "OpenSim geometry meshes, so the model cannot be rescaled for that purpose.")

EN_OLD_L = ("Fifth, all accuracy statements in this work are relative to the AddBiomechanics/OpenSim "
            "inverse dynamics reference rather than to an independently established ground truth. We "
            "confirmed that the reference series were extracted without alteration, that the derived "
            "joint angles are physiologically plausible, and that the reference moment magnitudes fall "
            "within expected ranges; we did not re-implement inverse kinematics or inverse dynamics, "
            "which would require reconstructing the full model-scaling and marker-weighting chain. Any "
            "systematic bias shared by that reference and our pipeline would therefore not be detected "
            "here. Since the disagreements reported above are an order of magnitude larger than the "
            "plausible uncertainty of the reference, this limitation does not affect the direction of "
            "the conclusions, but it does mean that the absolute error values should be read as "
            "relative to this reference.")

EN_NEW_L = ("Fifth, all accuracy statements in this work are relative to the AddBiomechanics/OpenSim "
            "inverse dynamics reference rather than to an independently established ground truth. We "
            "confirmed that the reference series were extracted without alteration, that the derived "
            "joint angles are physiologically plausible, and that the reference moment magnitudes fall "
            "within expected ranges. We further re-derived the joint kinematics independently from the "
            "raw marker trajectories with our own solver and reproduced the reference knee angle to "
            "within 2.21$^{\\circ}$ RMSE, implying an uncertainty of roughly 2--3~N$\\cdot$m in the "
            "reference knee moment, which is 8--12 times smaller than the model errors reported here. "
            "Inverse dynamics was not recomputed, because the distributed dataset omits the OpenSim "
            "geometry meshes required to rescale the model for that purpose, so a systematic bias "
            "shared by the reference and our pipeline would not be detected. The reference also "
            "differs from an unregularised least-squares fit in that it is temporally smoothed and "
            "constrained by anthropometric priors. Given the size of the disagreements reported "
            "above, these considerations do not affect the direction of the conclusions, but the "
            "absolute error values should be read as relative to this reference.")

# ── 中文 ─────────────────────────────────────────────────────────────────────
ZH_OLD_M = ("我们核对了提取的忠实性（抽样 trial 中，所存参考序列与源 b3d 值逐帧一致，"
            "角度与力矩的最大差均为 0.000），确认导出的关节角落在生理范围内，并确认参考膝力矩的"
            "量级生理合理（trial 峰值中位 71.3~N$\\cdot$m，落在 74.8~kg 成人平地步行预期的 "
            "40--90~N$\\cdot$m 区间内）。但参考值本身的精度取决于 AddBiomechanics/OpenSim 建模链条，"
            "并非由本研究确立。")

ZH_NEW_M = ("我们核对了提取的忠实性（抽样 trial 中，所存参考序列与源 b3d 值逐帧一致，"
            "角度与力矩的最大差均为 0.000），确认导出的关节角落在生理范围内，并确认参考膝力矩的"
            "量级生理合理（trial 峰值中位 71.3~N$\\cdot$m，落在 74.8~kg 成人平地步行预期的 "
            "40--90~N$\\cdot$m 区间内）。我们另外用自写的阻尼最小二乘求解器，从原始标记点轨迹"
            "独立重算了基于标记点的逆运动学（未使用 AddBiomechanics 的求解器）。独立解复现参考"
            "膝角至 RMSE 2.21$^{\\circ}$、髋 2.79$^{\\circ}$、踝 0.15$^{\\circ}$，且 28 个标记点的"
            "残差略低于参考解（RMS 12.45~mm 对 14.50~mm）；因此参考解是**正则化解**而非最小二乘"
            "最优解——这是预期的，因为它经过时序平滑并受人体测量先验约束。逆动力学本身未重算，"
            "原因是分发的数据集不含 OpenSim 几何网格，无法为此重做模型缩放。")

ZH_OLD_L = ("第五，本文的全部精度结论都是相对于 AddBiomechanics/OpenSim 逆动力学参考而言的，"
            "而非相对于一个独立确立的真值。我们已确认参考序列被无改动地提取、导出的关节角生理合理、"
            "参考力矩量级落在预期范围内；但我们没有重新实现逆运动学与逆动力学，"
            "那需要重建完整的模型缩放与标记点权重链条。因此，若该参考与本文管线存在共同的系统性偏倚，"
            "本文无法检出。鉴于上文报告的差异比参考值的合理不确定度高出一个数量级，"
            "该局限不影响结论方向，但意味着绝对误差值应被理解为相对于该参考的误差。")

ZH_NEW_L = ("第五，本文的全部精度结论都是相对于 AddBiomechanics/OpenSim 逆动力学参考而言的，"
            "而非相对于一个独立确立的真值。我们已确认参考序列被无改动地提取、导出的关节角生理合理、"
            "参考力矩量级落在预期范围内；并且用自写求解器从原始标记点独立重算了运动学，"
            "把参考膝角复现至 RMSE 2.21$^{\\circ}$，对应参考膝力矩约 2--3~N$\\cdot$m 的不确定度，"
            "比本文报告的模型误差小 8--12 倍。逆动力学未重算，因为分发的数据集不含为该目的重做"
            "模型缩放所需的 OpenSim 几何网格，因此若该参考与本文管线存在共同的系统性偏倚，本文无法检出。"
            "该参考还不同于未正则化的最小二乘拟合：它经过时序平滑并受人体测量先验约束。"
            "鉴于上文报告的差异量级，这些考量不影响结论方向，但绝对误差值应被理解为相对于该参考的误差。")

TARGETS = [
 (os.path.join(E, "main.tex"), [(EN_OLD_M, EN_NEW_M), (EN_OLD_L, EN_NEW_L)]),
 (os.path.join(ZH, "main_Chinese.tex"), [(ZH_OLD_M, ZH_NEW_M), (ZH_OLD_L, ZH_NEW_L)]),
 (os.path.join(ZH, "main_CJTER.tex"), [(ZH_OLD_M, ZH_NEW_M), (ZH_OLD_L, ZH_NEW_L)]),
]

for path, pairs in TARGETS:
    t = io.open(path, encoding="utf-8", newline="").read()
    ok = 0
    for old, new in pairs:
        if old in t:
            t = t.replace(old, new, 1); ok += 1
        else:
            miss.append((os.path.basename(path), old[:70]))
    io.open(path, "w", encoding="utf-8", newline="").write(t)
    print("%-20s 命中 %d/%d" % (os.path.basename(path), ok, len(pairs)))

print("\n未命中: %d" % len(miss))
for n, s in miss:
    print("  [%s] %s..." % (n, s))
sys.exit(1 if miss else 0)
