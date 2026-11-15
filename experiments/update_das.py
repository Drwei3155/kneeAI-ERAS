# -*- coding: utf-8 -*-
"""update_das.py — 在 Data Availability 中补入 v3 新增脚本"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

old = ("the cross-subject transfer analysis (\\texttt{ab07\\_with\\_gbm.py}).")
new = ("the cross-subject transfer analysis (\\texttt{ab07\\_with\\_gbm.py}), the load-substitution "
       "experiment (\\texttt{oracle\\_grf\\_experiment.py}, with the measured force series in "
       "\\texttt{measured\\_grf\\_ab06.npz}), the calibration analysis "
       "(\\texttt{ablation\\_calibration\\_route.py}), and the 49,002-frame moment decomposition "
       "(\\texttt{verify\\_decomposition\\_mask.py}, output in "
       "\\texttt{moment\\_decomposition\\_49002.json}).")

print("count:", t.count(old))
assert t.count(old) == 1
io.open(P, "w", encoding="utf-8", newline="\n").write(t.replace(old, new))
print("ok")
