# -*- coding: utf-8 -*-
"""fix_liu_anchor.py — 按 Liu 2025 补充表 S1 写明 2.39 的来历"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

old = ("The maximum-torque coefficients were calibrated so that a reference 70~kg adult maps to "
       "the population mean (2.39~N$\\cdot$m/kg);")
new = ("The maximum-torque coefficients were calibrated so that a reference 70~kg adult maps to "
       "the mean of the 20--40-year male band (2.39~N$\\cdot$m/kg, the mean of the 20--29 and "
       "30--39 groups at 60$^{\\circ}$/s, reported as 2.51 and 2.27~N$\\cdot$m/kg in that database);")

print(t.count(old))
assert t.count(old) == 1
io.open(P, "w", encoding="utf-8", newline="\n").write(t.replace(old, new))
print("ok")
