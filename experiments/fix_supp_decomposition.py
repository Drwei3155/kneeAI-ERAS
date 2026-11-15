# -*- coding: utf-8 -*-
"""fix_supp_decomposition.py"""
import io
import re

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex"
t = io.open(P, encoding="utf-8").read()

pat = re.compile(r"reference moment RMS\s+24\.87~N\$\\cdot\$m \(mean 4\.21\).*?load that feeds it\.", re.S)
print("matches:", len(pat.findall(t)))
assert len(pat.findall(t)) == 1

rep = ("reference moment RMS 22.35~N$\\cdot$m (mean 5.11); load-to-moment term RMS "
       "47.38~N$\\cdot$m (mean $+$31.97); gravitational term RMS 6.09~N$\\cdot$m (mean 5.98); "
       "inertial term RMS 2.36~N$\\cdot$m (mean 0.03). Under the oracle load the load-to-moment "
       "term becomes slightly larger (RMS 53.98, mean $+$36.95), which is the mechanism of the "
       "small deterioration. The amplitude error therefore resides in a transfer term whose RMS "
       "is roughly twice that of the reference, not in the load that feeds it.")
t = pat.sub(lambda _: rep, t)
io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("done")
