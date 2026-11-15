# -*- coding: utf-8 -*-
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex"
t = io.open(P, encoding="utf-8").read()
i = t.find("21.96")
print("idx:", i)
print(repr(t[i - 40:i + 40]))
print("count plain:", t.count("21.96"))
print("count with dollar:", t.count("21.96~N$\\cdot$m"))
