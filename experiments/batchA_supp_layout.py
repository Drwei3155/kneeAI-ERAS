# -*- coding: utf-8 -*-
"""batchA_supp_layout.py — 修补充材料 S1/S3 的长路径溢出（\texttt -> \path + emergencystretch）"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex"
t = io.open(P, encoding="utf-8").read()

# 1) 增加 emergencystretch（放在 \onehalfspacing 后）
old = "\\onehalfspacing\n"
new = "\\onehalfspacing\n\\setlength{\\emergencystretch}{2em}\n"
print("pre:", t.count(old))
assert t.count(old) == 1
t = t.replace(old, new)

# 2) 长路径 \texttt -> \path（url 宏包提供，允许在 / . - 处断行）
pairs = [
    ("\\texttt{experiments/reproduce.md}", "\\path{experiments/reproduce.md}"),
    ("\\texttt{experiments/requirements-analysis.txt}", "\\path{experiments/requirements-analysis.txt}"),
    ("\\texttt{experiments/train\\_correction\\_model.py}", "\\path{experiments/train_correction_model.py}"),
    ("\\texttt{experiments/run\\_final\\_analysis.py}", "\\path{experiments/run_final_analysis.py}"),
    ("\\texttt{experiments/results/final\\_analysis.json}", "\\path{experiments/results/final_analysis.json}"),
    ("\\texttt{gbm\\_correction\\_heldout.pkl}", "\\path{gbm_correction_heldout.pkl}"),
    ("\\texttt{experiments/ablation\\_engine\\_features.py}", "\\path{experiments/ablation_engine_features.py}"),
    ("\\texttt{experiments/sensitivity\\_peak\\_filter.py}", "\\path{experiments/sensitivity_peak_filter.py}"),
    ("\\texttt{experiments/results/sensitivity\\_peak\\_filter.json}", "\\path{experiments/results/sensitivity_peak_filter.json}"),
]
for old, new in pairs:
    c = t.count(old)
    print("path", c, "|", old[:60])
    if c:
        t = t.replace(old, new)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
