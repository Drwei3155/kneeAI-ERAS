#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_reference_disclosure.py — 确认三稿均已写入参考值来源披露
"""
import io, os, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ZH = os.path.join(E, "archive", "CJTER_Chinese")
FILES = [("main.tex", os.path.join(E, "main.tex")),
         ("main_Chinese.tex", os.path.join(ZH, "main_Chinese.tex")),
         ("main_CJTER.tex", os.path.join(ZH, "main_CJTER.tex"))]

KEYS = [
 ("方法学: 未独立重算", ["not independently recomputed", "未独立重算", "未独立重算"]),
 ("方法学: 提取忠实(0.000)", ["frame-by-frame", "逐帧一致", "逐帧一致"]),
 ("方法学: 峰值中位 71.3", ["71.3", "71.3", "71.3"]),
 ("方法学: 生理区间 40-90", ["40--90", "40--90", "40--90"]),
 ("方法学: 精度归属 AddBiomechanics/OpenSim", ["AddBiomechanics/OpenSim", "AddBiomechanics/OpenSim", "AddBiomechanics/OpenSim"]),
 ("局限: 相对参考而非独立真值", ["relative to the AddBiomechanics", "相对于 AddBiomechanics", "相对于 AddBiomechanics"]),
 ("局限: 未重新实现 IK/ID", ["did not re-implement inverse kinematics", "没有重新实现逆运动学", "没有重新实现逆运动学"]),
 ("局限: 共同偏倚无法检出", ["would therefore not be detected", "本文无法检出", "本文无法检出"]),
 ("局限: 不影响结论方向", ["does not affect the direction", "不影响结论方向", "不影响结论方向"]),
]

print("=" * 96)
print("参考值来源披露 — 三稿写入核验")
print("=" * 96)
bad = 0
for i, (name, path) in enumerate(FILES):
    t = io.open(path, encoding="utf-8", newline="").read()
    print("\n--- %s (%d 字符) ---" % (name, len(t)))
    for label, keys in KEYS:
        k = keys[i]
        n = t.count(k)
        mark = "OK " if n else "!! "
        if not n:
            bad += 1
        print("  [%s] %-38s '%s' x%d" % (mark, label, k[:44], n))

print("\n" + "=" * 96)
print("缺失项: %d" % bad)
print("=" * 96)
sys.exit(1 if bad else 0)
