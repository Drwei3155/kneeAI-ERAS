#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_tier1_edit.py — 确认 Tier 1 修改已生效且三稿一致
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ZH = os.path.join(E, "archive", "CJTER_Chinese")
FILES = [("main.tex", os.path.join(E, "main.tex")),
         ("main_Chinese.tex", os.path.join(ZH, "main_Chinese.tex")),
         ("main_CJTER.tex", os.path.join(ZH, "main_CJTER.tex"))]

# 应已消失的旧值 / 应出现的旧值
GONE = [("窗口 21 样本", "21 个样本的窗口长度"),
        ("窗口21样本", "窗口21样本"),
        ("min-floor 21", r"\\times 2 \+ 1\$,~21\)")]
GONE_EN = [("英文窗口21", r"~21\) samples, i\.e\., 21 samples"),
           ("覆盖全部步行片段", r"covering all available walking segments"),
           ("膝 0.12±0.11", r"0\.12~\$\\pm\$~0\.11"),
           ("踝 0.22±0.13(结果)", r"0\.22~\$\\pm\$~0\.13"),
           ("髋 0.21±0.30(结果)", r"0\.21~\$\\pm\$~0\.30")]
SHOULD = [("膝 0.082", r"0\.082"), ("踝 0.123", r"0\.123"), ("髋 0.161", r"0\.161"),
          ("57 平地步行 + 151 坡道", r"57"), ("151", r"151")]

print("=" * 96)
print("Tier 1 修改生效性核验")
print("=" * 96)
bad = 0
for name, path in FILES:
    t = io.open(path, encoding="utf-8", newline="").read()
    print("\n--- %s ---" % name)
    for label, pat in GONE + (GONE_EN if name == "main.tex" else []):
        n = len(re.findall(pat, t))
        if n:
            print("  [!! ] 旧表述残留: %-22s x%d" % (label, n)); bad += n
    for label, pat in SHOULD:
        n = len(re.findall(pat, t))
        mark = "OK " if n else "!! "
        if not n: bad += 1
        print("  [%s] %-24s x%d" % (mark, label, n))

print()
print("=" * 96)
print("论文 Tier1 数值 vs 冻结复算值 (results/tier1_engine_208.json)")
print("=" * 96)
CLAIM = {"膝": (0.0821, 0.0957), "踝": (0.1227, 0.1099), "髋": (0.1608, 0.2627)}
for name, path in FILES:
    t = io.open(path, encoding="utf-8", newline="").read()
    print("\n  %s:" % name)
    for j, (rm, sd) in CLAIM.items():
        # 找形如 0.082~±~0.096 或 0.082$\pm$0.096
        pat = re.escape("%.3f" % rm)
        hit = re.search(pat + r"[^0-9]{0,12}" + re.escape("%.3f" % sd), t)
        print("    %s RMSE=%.4f  ->  %s" % (j, rm, "已出现" if hit else "未找到匹配"))
print("\n不合规项: %d" % bad)
sys.exit(1 if bad else 0)
