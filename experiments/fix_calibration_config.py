# -*- coding: utf-8 -*-
"""fix_calibration_config.py — 明确标定比较的口径（引擎口径 vs 消融无界口径）"""
import io
import re

MAIN = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
SUPP = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex"

m = io.open(MAIN, encoding="utf-8").read()
pat = re.compile(r"\(scale only, with\s+no\s+offset:\s*21\.81~N\$\\cdot\$m\),\s+below\s+the\s+15-feature\s+correction"
                 r".*?engine\s+\(24\.53~N\$\\cdot\$m\)\.", re.S)
n = len(pat.findall(m))
print("main matches:", n)
assert n == 1
rep = ("(scale only, with no offset: 21.81~N$\\cdot$m), below the published correction as "
       "implemented in the engine (24.53~N$\\cdot$m) and at the level of the 15-feature model "
       "retrained on the same splits in the unbounded ablation configuration (21.96~N$\\cdot$m).")
m = pat.sub(lambda _: rep, m)
io.open(MAIN, "w", encoding="utf-8", newline="\n").write(m)

s = io.open(SUPP, encoding="utf-8").read()
pat2 = re.compile(r"and the\s+15-feature model retrained on the same splits achieves 21\.96~\$N\\cdot\$m\.")
n2 = len(pat2.findall(s))
print("supp matches:", n2)
if n2 == 1:
    s = pat2.sub(lambda _: ("and the 15-feature model retrained on the same splits achieves "
                            "21.96~$N\\cdot$m in the unbounded ablation configuration."), s)
    io.open(SUPP, "w", encoding="utf-8", newline="\n").write(s)
print("done")
