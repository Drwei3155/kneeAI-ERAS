#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
add_reference_disclosure.py — 补入"参考值来源与边界"披露 (三稿同步)
================================================================================
依据(本会话实测):
  * kinematics.csv 与 b3d processingPasses[0].pos 逐帧最大差 0.000e+00 (4 trial × 23 DOF)
  * dynamics.csv  与 b3d processingPasses[-1].tau 逐帧最大差 0.000e+00 (4 trial)
  * 110 个 trial 帧数配对、24 列齐全、关节角落在生理区间
  * 力矩峰值中位 71.3 N·m (平地步行生理区间 40-90)
"""
import io, os, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ZH = os.path.join(E, "archive", "CJTER_Chinese")

# ── 英文 ─────────────────────────────────────────────────────────────────────
EN_METHODS_ANCHOR = ("Reference ID moments, which follow the OpenSim flexor-positive "
                     "convention in the AddBiomechanics dataset, were negated before all "
                     "comparisons to align with the extensor-positive clinical convention "
                     "adopted by BiomechEngine.")
EN_METHODS_ADD = (
 " These reference moments are the product of the AddBiomechanics processing pipeline and "
 "are inherited as such: they were not independently recomputed here. We did verify that "
 "the extraction is faithful (the stored reference series match the source b3d values "
 "frame-by-frame to within 0.000$^{\\circ}$ and 0.000~N$\\cdot$m respectively across the "
 "trials checked), that the derived joint angles fall within physiological ranges, and "
 "that the reference knee moment magnitudes are physiologically plausible (median "
 "trial-peak 71.3~N$\\cdot$m, within the 40--90~N$\\cdot$m range expected for level-ground "
 "walking in a 74.8~kg adult). The accuracy of the reference itself, however, rests on the "
 "AddBiomechanics/OpenSim modelling chain and is not established by the present work.")

EN_LIM_ANCHOR = ("Fourth, the Tier~3 comparison is based on a healthy reference subject; the "
                 "pipeline has not been tested in patients with clinically confirmed strength "
                 "deficits (e.g., TKA or ACLR postoperative populations), and the normative "
                 "mapping assumes that the strength index scaling is appropriate across "
                 "heterogeneous clinical populations.")
EN_LIM_ADD = (
 " Fifth, all accuracy statements in this work are relative to the AddBiomechanics/OpenSim "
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

# ── 中文 ─────────────────────────────────────────────────────────────────────
ZH_METHODS_ANCHOR = ("参考 ID 力矩遵循 AddBiomechanics 数据集的 OpenSim 屈肌正号约定，"
                     "在所有比较前取负，以对齐 BiomechEngine 采用的伸肌正号临床约定。")
ZH_METHODS_ANCHOR2 = ("参考ID力矩遵循AddBiomechanics数据集的OpenSim屈肌正号约定，"
                      "在所有比较前取负，以对齐BiomechEngine采用的伸肌正号临床约定。")
ZH_METHODS_ADD = (
 " 这些参考力矩是 AddBiomechanics 处理流程的产物，本文按原样继承，未独立重算。"
 "我们核对了提取的忠实性（抽样 trial 中，所存参考序列与源 b3d 值逐帧一致，"
 "角度与力矩的最大差均为 0.000），确认导出的关节角落在生理范围内，并确认参考膝力矩的"
 "量级生理合理（trial 峰值中位 71.3~N$\\cdot$m，落在 74.8~kg 成人平地步行预期的 "
 "40--90~N$\\cdot$m 区间内）。但参考值本身的精度取决于 AddBiomechanics/OpenSim 建模链条，"
 "并非由本研究确立。")

ZH_LIM_ANCHOR = "第四，Tier~3 比较基于健康受试者，管线尚未在力量缺陷患者（如 TKA 或 ACLR 术后）中验证，且常模映射假定肌力指数缩放适用于异质的临床人群。"
ZH_LIM_ANCHOR_CJ = "第四，Tier~3比较基于健康受试者，管线尚未在力量缺陷患者（如TKA或ACLR术后）中验证，且常模映射假定肌力指数缩放适用于异质的临床人群。"
ZH_LIM_ADD = (
 "第五，本文的全部精度结论都是相对于 AddBiomechanics/OpenSim 逆动力学参考而言的，"
 "而非相对于一个独立确立的真值。我们已确认参考序列被无改动地提取、导出的关节角生理合理、"
 "参考力矩量级落在预期范围内；但我们没有重新实现逆运动学与逆动力学，"
 "那需要重建完整的模型缩放与标记点权重链条。因此，若该参考与本文管线存在共同的系统性偏倚，"
 "本文无法检出。鉴于上文报告的差异比参考值的合理不确定度高出一个数量级，"
 "该局限不影响结论方向，但意味着绝对误差值应被理解为相对于该参考的误差。")

TARGETS = [
 (os.path.join(E, "main.tex"), [
   (EN_METHODS_ANCHOR, EN_METHODS_ANCHOR + EN_METHODS_ADD),
   (EN_LIM_ANCHOR, EN_LIM_ANCHOR + EN_LIM_ADD),
 ]),
 (os.path.join(ZH, "main_Chinese.tex"), [
   (ZH_METHODS_ANCHOR, ZH_METHODS_ANCHOR + ZH_METHODS_ADD),
   (ZH_LIM_ANCHOR, ZH_LIM_ANCHOR + ZH_LIM_ADD),
 ]),
 (os.path.join(ZH, "main_CJTER.tex"), [
   (ZH_METHODS_ANCHOR2, ZH_METHODS_ANCHOR2 + ZH_METHODS_ADD),
   (ZH_LIM_ANCHOR_CJ, ZH_LIM_ANCHOR_CJ + ZH_LIM_ADD),
 ]),
]

miss = 0
for path, pairs in TARGETS:
    t = io.open(path, encoding="utf-8", newline="").read()
    ok = 0
    for old, new in pairs:
        if old in t:
            t = t.replace(old, new, 1); ok += 1
        else:
            print("   未命中 [%s]: %s" % (os.path.basename(path), old[:80]))
    io.open(path, "w", encoding="utf-8", newline="").write(t)
    print("%-20s 命中 %d/%d" % (os.path.basename(path), ok, len(pairs)))
    miss += len(pairs) - ok

print("\n未命中合计: %d" % miss)
sys.exit(1 if miss else 0)
