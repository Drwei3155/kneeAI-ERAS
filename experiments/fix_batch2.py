# -*- coding: utf-8 -*-
"""第 2 批修正：剩余数值错误 + 两处事实性矛盾（Camargo、MDC、two subjects）。"""
import shutil
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
MAIN = MF / "main.tex"
t = MAIN.read_text(encoding="utf-8")

EDITS = [
    # --- MAE 的 SD ---
    ("MAE = 0.033~$\\pm$~0.03$^{\\circ}$",
     "MAE = 0.033~$\\pm$~0.022$^{\\circ}$",
     "MAE SD 0.03 -> 0.022"),

    # --- 讨论段"21.0% of the RMSE reduction" ---
    ("costs 21.0\\% of the RMSE reduction",
     "costs 15.6\\% of the RMSE reduction (4.61 of 29.61~N$\\cdot$m)",
     "讨论段 21.0% -> 15.6%"),

    # --- 结论段"21.0% of the RMSE reduction" ---
    ("contributes a real and measurable 21.0\\% of the RMSE reduction",
     "contributes a real and measurable 15.6\\% of the RMSE reduction",
     "结论段 21.0% -> 15.6%"),

    # --- pooled vs per-trial 谁更"好看"：说反了 ---
    ("here they differed by 10\\% (24.53 versus 26.78~N$\\cdot$m), the per-trial average flattering the model.",
     "here they differed by about 9\\% (24.53 versus 26.78~N$\\cdot$m); the pooled figure is the lower and therefore the more flattering of the two.",
     "flattering 方向修正 + 10%->9%"),

    # --- Camargo 数据来源矛盾 ---
    ("Data from the Camargo et al.\\ (2021) open-source dataset \\citep{camargo2021comprehensive} "
     "were assessed during preliminary analysis but were found to be incomplete for the required "
     "trial formats and were therefore not used in the primary analysis.",
     "The seven subjects analysed here are the Camargo et al.\\ (2021) cohort as re-processed and "
     "distributed within AddBiomechanics \\citep{camargo2021comprehensive, werling2023addbiomechanics}; "
     "the source dataset in its directly distributed form was assessed during preliminary analysis "
     "and found incomplete for the required trial formats, so it was accessed through AddBiomechanics "
     "rather than directly.",
     "Camargo 数据来源"),

    # --- 摘要 MDC 与正文矛盾 ---
    ("Its minimal detectable change exceeds the 20--40\\% deficits reported clinically, confining this "
     "configuration to population-level screening",
     "Its minimal detectable change (26.9\\% of the mean trial-peak moment) is of the same order as the "
     "20--40\\% strength deficits reported clinically and cannot resolve deficits at the lower end of "
     "that range, confining this configuration to population-level screening",
     "摘要 MDC 表述"),

    # --- 局限性仍写 two subjects ---
    ("The assessment was also confined to two healthy subjects and to level-ground walking.",
     "The assessment was also confined to seven healthy adults and to level-ground walking.",
     "two healthy subjects -> seven"),
]

print("=" * 84)
print("第 2 批：数值 + 事实矛盾")
print("=" * 84)
ok = 0
for old, new, lab in EDITS:
    n = t.count(old)
    if n != 1:
        print("  [SKIP] %-30s found %d" % (lab, n))
        continue
    t = t.replace(old, new)
    print("  [ OK ] %s" % lab)
    ok += 1

MAIN.write_text(t, encoding="utf-8")
print("\n  applied: %d / %d" % (ok, len(EDITS)))

# 复核
print("\n--- 复核 ---")
for k in ["21.0\\% of the RMSE", "two healthy", "exceeds the 20--40", "not used in the primary"]:
    print("  %-24s 残留 %d" % (k, t.count(k)))
