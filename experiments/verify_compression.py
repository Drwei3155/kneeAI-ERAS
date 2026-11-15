#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_compression.py — 核验精简后实质性内容与数值未丢失
================================================================================
对照: 备份文件 (.bak_before_step3 / .bak_before_intro) vs 当前文件
检查: 关键数值与关键论断是否仍存在
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
cur = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()
ref = io.open(os.path.join(E, "main.tex.bak_before_step3"), encoding="utf-8", newline="").read()

# 精简涉及的关键数值与论断 (必须保留)
KEEP = [
    # 数值
    ("53.22", "未校正基线 RMSE"), ("26.78", "GBM 校正 RMSE"), ("0.283", "未校正 r"),
    ("0.226", "校正后 r"), ("0.144", "trial 内 ICC"), ("0.016", "GRF 池化 r"),
    ("0.079", "缩放系数"), ("5.73", "常数偏移"), ("0.2\\%", "2参数 vs 15特征"),
    ("4.61", "移除物理特征的代价"), ("21.0\\%", "21.0% 贡献"),
    ("36.91", "置换 M_net"), ("7.2", "7.2 倍"), ("4.0\\%", "仅物理特征差距"),
    ("1.82", "池化偏倚"),
    # 论断
    ("frame-locked", "载荷波形帧锁定"),
    ("regression to the mean", "非经典均值回归"),
    ("state-dependent error surface", "状态依赖误差曲面"),
    ("does not permit the GRF correction to be disabled", "无法单独禁用 GRF 校正"),
    ("phase-conditioned", "相位条件化变体"),
    ("swing, where the true vertical GRF is zero", "摆动相 GRF 为零"),
    ("21.885", "特征构造差异 21.885"), ("21.880", "特征构造差异 21.880"),
    ("46.01", "AB07 旧值缺陷披露"), ("30.91", "AB07 新值"),
    ("2.21", "独立 IK 膝角 RMSE"),
    ("age\\_years", "age_years 不可靠"), ("male", "AB07 性别冲突披露"),
    ("missing\\_GRF\\_reason", "missingGRF 掩码"),
]

print("=" * 92)
print("精简后关键内容保全核验  (基线: step3 之前)")
print("=" * 92)
base = {k: ref.count(k) for k, _ in KEEP}
now = {k: cur.count(k) for k, _ in KEEP}
lost = []
for k, label in KEEP:
    b, n = base[k], now[k]
    if b > 0 and n == 0:
        lost.append((label, k)); mark = "**丢失**"
    elif b > 0 and n < b:
        mark = "减少 %d->%d" % (b, n)
    elif n > 0:
        mark = "保留"
    else:
        mark = "本就无"
    print("  %-30s %-12s %s" % (label, k[:14], mark))

print()
print("=" * 92)
print("篇幅")
print("=" * 92)
def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))
print("  基线(step3前): %d 词" % wc(ref))
print("  当前         : %d 词  (减 %d)" % (wc(cur), wc(ref) - wc(cur)))
print("  目标         : 约 12,000 词  -> 还需减 %d" % max(0, wc(cur) - 12000))

print()
if lost:
    print("!! 丢失项 %d 个:" % len(lost))
    for l, k in lost:
        print("   - %s (%s)" % (l, k))
else:
    print("OK: 无关键内容丢失")
sys.exit(1 if lost else 0)
