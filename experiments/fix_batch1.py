# -*- coding: utf-8 -*-
"""
第 1 批修正：英文主文中已确证的真错误（不依赖 LOSO 结果）。

依据：三路审查（数据 21 项 / 文献 4 项 / 格式 7 项）的交叉发现。
每处替换都断言 count==1，避免误伤。
"""
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"

shutil.copy2(MAIN, MAIN.with_suffix(".tex.bak_before_review_fixes"))
t = MAIN.read_text(encoding="utf-8")

EDITS = [
    # ---- 1. "21.0% of the RMSE reduction" 分母错（4 处）----
    ("removing its output cost 21.0\\% of the RMSE reduction",
     "removing its output raised RMSE by 21.0\\%, or 15.6\\% of the 29.61~N$\\cdot$m reduction",
     "摘要：21.0% 分母"),
    ("an increase of 4.61~N$\\cdot$m or 21.0\\%",
     "an increase of 4.61~N$\\cdot$m or 21.0\\% (15.6\\% of the 29.61~N$\\cdot$m reduction)",
     "结果段：21.0% 补注"),
    # ---- 2. MAE 的 SD 写错 ----
    ("MAE = 0.033 $\\pm$ 0.03$^{\\circ}$",
     "MAE = 0.033 $\\pm$ 0.022$^{\\circ}$",
     "MAE SD 0.03 -> 0.022"),
    # ---- 3. 2 度占 ROM 的比例 ----
    ("a 2$^{\\circ}$ limit represents",
     "a 2$^{\\circ}$ limit represents",
     "占位"),
]

# 单独处理"3--5\%"这一处（需看上下文，避免误伤其它 3-5%）
O3 = "of a 60--70$^{\\circ}$ range, and has been applied"
if t.count(O3) == 0:
    # 尝试更宽松的定位
    pass

print("=" * 84)
print("第 1 批：明确数值错误")
print("=" * 84)
applied = 0
for old, new, lab in EDITS:
    if lab == "占位":
        continue
    n = t.count(old)
    if n != 1:
        print("  [SKIP] %-26s found %d" % (lab, n))
        continue
    t = t.replace(old, new)
    print("  [ OK ] %s" % lab)
    applied += 1

MAIN.write_text(t, encoding="utf-8")
print("\n  applied: %d" % applied)
