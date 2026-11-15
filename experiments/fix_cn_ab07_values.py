# -*- coding: utf-8 -*-
"""
修正中文稿中 AB07 的 4 处过期数值。

来源：这两组值来自"AB06 参数被错误用于 AB07"的旧运行（RMSE SD 12.106、r 0.078999）。
英文稿早已修正为 SD 9.09、r 0.081（权威：30.909 ± 9.086、r 0.0808）。

**注意**：正文中的 `$0.079 \\cdot M_{\\text{net}} + 5.73$` 是两参数仿射的斜率，
是正确值，绝不可改。因此所有替换都绑定 `± 0.225` 或 `±9.09` 等上下文。
"""
import shutil
from pathlib import Path

BASE = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese")

# (文件, 旧串, 新串, 说明)
EDITS = [
    # --- 全稿正文 L159 ---
    ("main_Chinese.tex",
     r"膝力矩 RMSE = 30.91~±~12.11~N·m，ICC(2,1)~=~0.055~±~0.147，Pearson~$r$ = 0.079~±~0.225。",
     r"膝力矩 RMSE = 30.91~±~9.09~N·m，ICC(2,1)~=~0.055~±~0.147，Pearson~$r$ = 0.081~±~0.225。",
     "全稿正文 SD 12.11->9.09, r 0.079->0.081"),
    # --- 全稿表格 L208 ---
    ("main_Chinese.tex",
     r"& 膝，无 GBM（AB07） & 95 / 56,297 & 30.91 ± 9.09 & 0.055 ± 0.147 & 0.079 ± 0.225 \\",
     r"& 膝，无 GBM（AB07） & 95 / 56,297 & 30.91 ± 9.09 & 0.055 ± 0.147 & 0.081 ± 0.225 \\",
     "全稿表 AB07 r 0.079->0.081"),
    # --- 短稿正文 L129 ---
    ("main_CJTER.tex",
     r"AB07上的膝力矩RMSE = 30.91~±~12.11~N·m，ICC(2,1)~=~0.055~±~0.147，Pearson~$r$ = 0.079~±~0.225。",
     r"AB07上的膝力矩RMSE = 30.91~±~9.09~N·m，ICC(2,1)~=~0.055~±~0.147，Pearson~$r$ = 0.081~±~0.225。",
     "短稿正文 SD 12.11->9.09, r 0.079->0.081"),
    # --- 短稿表格 L245 ---
    ("main_CJTER.tex",
     r"& 膝，无GBM（AB07） & 95 / 56,297 & 30.91$\pm$9.09 & 0.055$\pm$0.147 & 0.079$\pm$0.225 \\",
     r"& 膝，无GBM（AB07） & 95 / 56,297 & 30.91$\pm$9.09 & 0.055$\pm$0.147 & 0.081$\pm$0.225 \\",
     "短稿表 AB07 r 0.079->0.081"),
]

cache = {}
for fname, old, new, lab in EDITS:
    p = BASE / fname
    if fname not in cache:
        shutil.copy2(p, p.with_suffix(".tex.bak_before_ab07_value_fix"))
        cache[fname] = p.read_text(encoding="utf-8")
    t = cache[fname]
    n = t.count(old)
    if n != 1:
        print("  [SKIP] %-40s found %d" % (lab, n))
        continue
    cache[fname] = t.replace(old, new)
    print("  [ OK ] %s" % lab)

for fname, text in cache.items():
    (BASE / fname).write_text(text, encoding="utf-8")

# 复核：确认斜率 0.079 未被误改
print("\n--- 复核：仿射斜率 0.079 应仍存在 ---")
for fname in cache:
    t = (BASE / fname).read_text(encoding="utf-8")
    slope = t.count(r"$0.079 \cdot M_{\text{net}} + 5.73$")
    bad = t.count("12.11")
    bad_r = t.count("0.079~±~0.225") + t.count("0.079 ± 0.225") + t.count("0.079$\\pm$0.225")
    print("  %-18s 斜率句 %d 处  残留12.11 %d  残留0.079±0.225 %d" % (fname, slope, bad, bad_r))
