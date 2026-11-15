# -*- coding: utf-8 -*-
"""batchB_s3_sensitivity.py — S3 补 sex/age 敏感性句（修正匹配）"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex"
t = io.open(P, encoding="utf-8").read()

old = r"\path{experiments/results/sensitivity_peak_filter.json})."
new = (old + " Using the header's placeholder age (20) instead of the analysis value (28) gave identical AB06 metrics, "
       "and using the header's \\texttt{male} sex field for AB07 instead of the analysis configuration gave identical "
       "AB07 physical-model metrics; neither field therefore affects the reported results.")
print("count:", t.count(old))
assert t.count(old) == 1
io.open(P, "w", encoding="utf-8", newline="\n").write(t.replace(old, new))
print("ok")
