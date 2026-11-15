# -*- coding: utf-8 -*-
"""fix_decomposition_numbers.py — 把分解数字改为论文 49,002 帧口径的可复现值"""
import io
import re

MAIN = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
SUPP = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex"

m = io.open(MAIN, encoding="utf-8").read()

old1 = "(RMS 50.3~N$\\cdot$m; reference RMS 24.9~N$\\cdot$m)"
new1 = "(RMS 47.4~N$\\cdot$m; reference RMS 22.3~N$\\cdot$m)"
print("main1", m.count(old1))
assert m.count(old1) == 1
m = m.replace(old1, new1)

pat = re.compile(r"the reference moment has an RMS of\s+24\.9~N\$\\cdot\$m.*?inertial terms\.", re.S)
n = len(pat.findall(m))
print("main2", n)
assert n == 1
rep = ("the reference moment has an RMS of 22.3~N$\\cdot$m and a mean of $+$5.1~N$\\cdot$m, "
       "whereas the load-to-moment term alone has an RMS of 47.4~N$\\cdot$m and a mean of "
       "$+$32.0~N$\\cdot$m, against 6.1~N$\\cdot$m for the gravitational and 2.4~N$\\cdot$m for "
       "the inertial terms.")
m = pat.sub(lambda _: rep, m)
io.open(MAIN, "w", encoding="utf-8", newline="\n").write(m)

s = io.open(SUPP, encoding="utf-8").read()
pairs = [
    ("24.87~$N\\cdot$m (mean 4.21)", "22.35~$N\\cdot$m (mean 5.11)"),
    ("RMS 50.28~$N\\cdot$m (mean $+$36.94)", "RMS 47.38~$N\\cdot$m (mean $+$31.97)"),
    ("RMS 6.20~$N\\cdot$m (mean 6.10)", "RMS 6.09~$N\\cdot$m (mean 5.98)"),
    ("RMS 2.36~$N\\cdot$m (mean\n0.12)", "RMS 2.36~$N\\cdot$m (mean\n0.03)"),
    ("RMS 53.82, mean\n$+$40.34", "RMS 53.98, mean\n$+$36.95"),
]
for old, new in pairs:
    c = s.count(old)
    print("supp", c, old[:40])
    if c == 1:
        s = s.replace(old, new)
io.open(SUPP, "w", encoding="utf-8", newline="\n").write(s)
print("done")
