#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
add_reference_disclosure2.py — 补齐中文两稿的参考值披露 (措辞对齐实际原文)
================================================================================
main.tex 已在前一轮成功写入 2/2; 本脚本只处理两份中文稿。
"""
import io, os, sys

ZH = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"

ZH_METHODS_ADD = (
 " 这些参考力矩是 AddBiomechanics 处理流程的产物，本文按原样继承，未独立重算。"
 "我们核对了提取的忠实性（抽样 trial 中，所存参考序列与源 b3d 值逐帧一致，"
 "角度与力矩的最大差均为 0.000），确认导出的关节角落在生理范围内，并确认参考膝力矩的"
 "量级生理合理（trial 峰值中位 71.3~N$\\cdot$m，落在 74.8~kg 成人平地步行预期的 "
 "40--90~N$\\cdot$m 区间内）。但参考值本身的精度取决于 AddBiomechanics/OpenSim 建模链条，"
 "并非由本研究确立。")

ZH_LIM_ADD = (
 "第五，本文的全部精度结论都是相对于 AddBiomechanics/OpenSim 逆动力学参考而言的，"
 "而非相对于一个独立确立的真值。我们已确认参考序列被无改动地提取、导出的关节角生理合理、"
 "参考力矩量级落在预期范围内；但我们没有重新实现逆运动学与逆动力学，"
 "那需要重建完整的模型缩放与标记点权重链条。因此，若该参考与本文管线存在共同的系统性偏倚，"
 "本文无法检出。鉴于上文报告的差异比参考值的合理不确定度高出一个数量级，"
 "该局限不影响结论方向，但意味着绝对误差值应被理解为相对于该参考的误差。")

TARGETS = [
 (os.path.join(ZH, "main_Chinese.tex"),
  "Tier~2 评估 BiomechEngine 估算的膝关节力矩与 AddBiomechanics 逆动力学（ID）参考力矩之间的一致性。",
  "AB06 的未校正物理模型作为基线对照。",
  "第四，Tier~3 比较基于健康受试者，管线尚未在力量缺陷患者（如 TKA 或 ACLR 术后）中验证，且常模映射假定肌力指数缩放适用于异质的临床人群。"),
 (os.path.join(ZH, "main_CJTER.tex"),
  "评估BiomechEngine估算膝关节力矩与AddBiomechanics逆动力学参考的一致性。",
  "未校正物理模型作为基线对照。",
  "第四，Tier~3比较基于健康受试者，管线尚未在力量缺陷患者（如TKA或ACLR术后）中验证。"),
]

miss = 0
for path, m_anchor, m_end, l_anchor in TARGETS:
    t = io.open(path, encoding="utf-8", newline="").read()
    n = os.path.basename(path)
    ok = 0
    if m_end in t:
        t = t.replace(m_end, m_end + ZH_METHODS_ADD, 1); ok += 1
    else:
        print("  未命中 [%s] 方法学末尾锚点: %s" % (n, m_end[:60]))
    if l_anchor in t:
        t = t.replace(l_anchor, l_anchor + ZH_LIM_ADD, 1); ok += 1
    else:
        print("  未命中 [%s] 局限锚点: %s" % (n, l_anchor[:60]))
    io.open(path, "w", encoding="utf-8", newline="").write(t)
    print("%-20s 命中 %d/2" % (n, ok))
    miss += 2 - ok

print("\n未命中合计: %d" % miss)
sys.exit(1 if miss else 0)
