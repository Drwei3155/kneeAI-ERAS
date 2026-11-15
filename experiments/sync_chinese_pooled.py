# -*- coding: utf-8 -*-
"""
第 1 步：把英文稿的四处口径修正同步到两份中文稿。

与英文稿同源的错误：
  1. 表「RMSE，池化帧级」行的 AB07 列填成了逐 trial 均值 30.91/19.51
     → 真 pooled 为 31.57 / 17.80
  2. 表「Pearson r（池化帧级）」行实为逐 trial 均值 → 改标签
  3. 正文「池化帧级 RMSE 由 30.91…降至 19.51…；相应的逐 trial 平均 RMSE 由
     30.91 降至 19.51」既标错标签、又有重复从句 → 改为「逐 trial 平均 RMSE」并删重复
  4. 正文「校正把 RMSE 由 53.22…」→ 加「逐 trial 平均」
  5. 正文「帧级 Pearson r：未校正 0.283 vs. 校正后 0.226」→ 改为「逐 trial 平均 Pearson r」
"""
import shutil
from pathlib import Path

BASE = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese")

EDITS = [
    # 1. 池化帧级 RMSE 行的 AB07 两列
    ("RMSE，池化帧级（N$\\cdot$m）   & 30.91 & 19.51 & 51.57 & 24.53 \\\\",
     "RMSE，池化帧级（N$\\cdot$m）   & 31.57 & 17.80 & 51.57 & 24.53 \\\\",
     "池化帧级 RMSE 的 AB07 列"),
    # 2. r 行标签
    ("Pearson $r$（池化帧级）        & 0.081 & $-$0.049 & 0.283 & 0.226 \\\\",
     "Pearson $r$（逐 trial 均值）    & 0.081 & $-$0.049 & 0.283 & 0.226 \\\\",
     "r 行标签"),
    # 3. 正文重复从句 + 标签
    ("池化帧级 RMSE 由 30.91~N$\\cdot$m（未校正）降至 19.51~N$\\cdot$m（校正后），"
     "降幅 36.9\\%；相应的逐 trial 平均 RMSE 由 30.91 降至 19.51~N$\\cdot$m。",
     "逐 trial 平均 RMSE 由 30.91~N$\\cdot$m（未校正）降至 19.51~N$\\cdot$m（校正后），"
     "降幅 36.9\\%。",
     "正文重复从句"),
    # 4. AB06 镜像句
    ("校正把 RMSE 由 53.",
     "校正把逐 trial 平均 RMSE 由 53.",
     "AB06 镜像句限定口径"),
    # 5. §讨论中的「帧级 Pearson r」
    ("并未在帧级 Pearson~$r$ 上优于未校正基线（$r$：未校正 0.283 vs.\\ 校正后 0.226）",
     "并未在逐 trial 平均 Pearson~$r$ 上优于未校正基线（$r$：未校正 0.283 vs.\\ 校正后 0.226）",
     "讨论段 r 口径"),
    ("并未改善帧级Pearson~$r$（无GBM: 0.283 vs.\\ GBM校正: 0.226）",
     "并未改善逐 trial 平均 Pearson~$r$（无GBM: 0.283 vs.\\ GBM校正: 0.226）",
     "讨论段 r 口径（短稿）"),
]

for name in ("main_Chinese.tex", "main_CJTER.tex"):
    p = BASE / name
    if not p.exists():
        print("  [MISS]", name); continue
    shutil.copy2(p, p.with_suffix(".tex.bak_before_pooled_sync"))
    t = p.read_text(encoding="utf-8")
    print("=" * 88)
    print(name)
    print("=" * 88)
    for old, new, lab in EDITS:
        n = t.count(old)
        if n != 1:
            print("  [skip] %-28s found %d" % (lab, n)); continue
        t = t.replace(old, new)
        print("  [ OK ] %s" % lab)
    p.write_text(t, encoding="utf-8")
