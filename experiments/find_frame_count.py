#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
find_frame_count.py — 反查 96,107 帧对应哪个 trial 集合
================================================================================
论文 Tier1 声称 208 trials / 96,107 帧。已知:
    split0+1 = 110 trials / 65,072 帧
本脚本穷举组合, 找出 96,107 与 208 的来源。
"""
import io, os, sys, itertools
import pandas as pd

TRIALS = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\results\run_addbiomech\ab06_trials"
TARGET_F, TARGET_N = 96107, 208

split_info = {}
for sp in sorted(os.listdir(TRIALS)):
    spd = os.path.join(TRIALS, sp)
    if not os.path.isdir(spd): continue
    lens = []
    for td in sorted(os.listdir(spd)):
        f = os.path.join(spd, td)
        if not os.path.isdir(f): continue
        k = next((x for x in os.listdir(f) if x.endswith("_kinematics.csv")), None)
        if not k: continue
        try:
            n = len(pd.read_csv(os.path.join(f, k)))
        except Exception:
            continue
        lens.append(n)
    split_info[sp] = lens
    print("  %-14s %4d trials  %8d 帧" % (sp, len(lens), sum(lens)))

print()
print("目标: %d 帧 / %d trials" % (TARGET_F, TARGET_N))
print()
names = list(split_info)
found = []
for r in range(1, len(names) + 1):
    for combo in itertools.combinations(names, r):
        n = sum(len(split_info[c]) for c in combo)
        fr = sum(sum(split_info[c]) for c in combo)
        if abs(fr - TARGET_F) <= 50 or n == TARGET_N:
            found.append((combo, n, fr))
if found:
    print("接近 96,107 帧 或 208 trials 的组合:")
    for combo, n, fr in found:
        print("  %-52s %4d trials  %8d 帧  (差 %+d)" % ("+".join(combo), n, fr, fr - TARGET_F))
else:
    print("没有任何 split 子集给出 96,107 帧或 208 trials")

# 也看看"每 trial 取子集帧数"的可能: 49,002 + 47,105 ?
print()
print("参考: 其他已知帧数")
print("  Tier2 评估集 (97 trial, gt!=0 掩码后) = 49,002 帧")
print("  AB07 split0+1 = 77,775 帧 (56,297 after mask)")
print("  65,072 (AB06 split0+1 原始) + 31,035 = 96,107 ?")
print("  96,107 - 65,072 = %d" % (TARGET_F - 65072))
print("  96,107 - 49,002 = %d" % (TARGET_F - 49002))
print("  96,107 = 3 x 32,036 ? %s" % (TARGET_F / 3))
