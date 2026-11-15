# -*- coding: utf-8 -*-
import io

p = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(p, encoding="utf-8").read()
o = r" the dashed line marks zero and the dotted lines the 95\% limits of agreement ($\pm$0.16$^{\circ}$)."
n = r" the dashed line marks zero."
print(t.count(o))
assert t.count(o) == 1
io.open(p, "w", encoding="utf-8", newline="\n").write(t.replace(o, n))
print("ok")
