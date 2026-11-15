# -*- coding: utf-8 -*-
"""rename_tier3.py — Tier 3 由 face validity 改为 internal consistency"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
t = io.open(P, encoding="utf-8").read()

REPS = [
    (r"\subsection{Tier 3: Clinical Face Validity}",
     r"\subsection{Tier 3: Internal Consistency Assessment}"),
    (r"\textbf{Tier 3 --- Clinical face validity$^\dagger$}",
     r"\textbf{Tier 3 --- Internal consistency$^\dagger$}"),
    (r"$^\dagger$Tier~3 reports clinical face-validity outcomes",
     r"$^\dagger$Tier~3 reports internal-consistency outcomes"),
    (r"\caption{Tier~3 clinical face validity:",
     r"\caption{Tier~3 internal consistency:"),
    ("for the Tier~3 clinical face validity comparison",
     "for the Tier~3 internal-consistency comparison"),
]

for old, new in REPS:
    c = t.count(old)
    print(c, old[:60])
    assert c == 1, old
    t = t.replace(old, new)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
