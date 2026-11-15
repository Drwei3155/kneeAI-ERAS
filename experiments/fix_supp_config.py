# -*- coding: utf-8 -*-
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex"
t = io.open(P, encoding="utf-8").read()
old = "achieves 21.96~N$\\cdot$m."
new = "achieves 21.96~$N\\cdot$m in the unbounded ablation configuration."
print("count:", t.count(old))
assert t.count(old) == 1
io.open(P, "w", encoding="utf-8", newline="\n").write(t.replace(old, new))
print("ok")
