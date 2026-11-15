#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dedup_disclosure.py — 去除重复插入的"参考值来源披露"段落
================================================================================
原因: add_reference_disclosure.py 已给 main_Chinese.tex 写入过局限段,
      随后 add_reference_disclosure2.py 又写入一次 -> 出现两份相同段落。
做法: 对 main_Chinese.tex 的局限段, 若出现 2 次则删除第 2 次。
"""
import io, os, sys

ZH = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"
P = os.path.join(ZH, "main_Chinese.tex")

LIM = ("第五，本文的全部精度结论都是相对于 AddBiomechanics/OpenSim 逆动力学参考而言的，"
       "而非相对于一个独立确立的真值。我们已确认参考序列被无改动地提取、导出的关节角生理合理、"
       "参考力矩量级落在预期范围内；但我们没有重新实现逆运动学与逆动力学，"
       "那需要重建完整的模型缩放与标记点权重链条。因此，若该参考与本文管线存在共同的系统性偏倚，"
       "本文无法检出。鉴于上文报告的差异比参考值的合理不确定度高出一个数量级，"
       "该局限不影响结论方向，但意味着绝对误差值应被理解为相对于该参考的误差。")

METH = (" 这些参考力矩是 AddBiomechanics 处理流程的产物，本文按原样继承，未独立重算。"
        "我们核对了提取的忠实性（抽样 trial 中，所存参考序列与源 b3d 值逐帧一致，"
        "角度与力矩的最大差均为 0.000），确认导出的关节角落在生理范围内，并确认参考膝力矩的"
        "量级生理合理（trial 峰值中位 71.3~N$\\cdot$m，落在 74.8~kg 成人平地步行预期的 "
        "40--90~N$\\cdot$m 区间内）。但参考值本身的精度取决于 AddBiomechanics/OpenSim 建模链条，"
        "并非由本研究确立。")

t = io.open(P, encoding="utf-8", newline="").read()
print("处理前:")
for name, seg in (("局限段", LIM), ("方法学段", METH)):
    print("  %s 出现 %d 次" % (name, t.count(seg)))

# 局限段: 保留 1 份
n = t.count(LIM)
if n > 1:
    first = t.find(LIM)
    # 删除第二次及其后
    head = t[:first + len(LIM)]
    tail = t[first + len(LIM):].replace(LIM, "", n - 1)
    t = head + tail
    print("  局限段: 删除 %d 份重复" % (n - 1))

n2 = t.count(METH)
if n2 > 1:
    first = t.find(METH)
    head = t[:first + len(METH)]
    tail = t[first + len(METH):].replace(METH, "", n2 - 1)
    t = head + tail
    print("  方法学段: 删除 %d 份重复" % (n2 - 1))

io.open(P, "w", encoding="utf-8", newline="").write(t)

t2 = io.open(P, encoding="utf-8", newline="").read()
print("处理后:")
for name, seg in (("局限段", LIM), ("方法学段", METH)):
    print("  %s 出现 %d 次" % (name, t2.count(seg)))
sys.exit(0 if (t2.count(LIM) == 1 and t2.count(METH) == 1) else 1)
