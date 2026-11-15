# -*- coding: utf-8 -*-
"""add_dataflow_table.py — 在 Methods 2.1 插入数据流表与 97+593=690 的说明"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"
lines = io.open(P, encoding="utf-8").read().split("\n")

anchor = "A second subject, AB07 (female, 55~kg, 1.65~m, BMI 20.2~kg/m$^{2}$)"
idx = [i for i, l in enumerate(lines) if l.startswith(anchor)]
assert len(idx) == 1, idx
i = idx[0]

block = r"""
The 97 evaluation trials and the 593 replication trials are disjoint and are drawn from
different subjects; together they form the 690 trials used for leave-one-subject-out
training (Table~\ref{tab:dataflow}).

\begin{table}[htbp]
\centering
\caption{Data flow. Each AddBiomechanics data split is one collection session containing
many trials; a trial is one continuous recording, typically 0.5--3.5~s. The 97 AB06
evaluation trials and the 593 trials contributed by the other six subjects are disjoint and
together form the 690 trials used for leave-one-subject-out training. The correction model
was trained on 358 trials (156,592 frames) from AB06 splits~2--4 after the same activity and
peak-moment filters.}
\label{tab:dataflow}
\footnotesize
\setlength{\tabcolsep}{3pt}
\begin{tabular}{@{}l p{4.3cm} r r p{4.5cm}@{}}
\hline
Subject & Splits used & Trials & Frames & Role \\
\hline
AB06 & 0--1 (level walking); 2--4 (ramp, stair) & 97 & 49,002 & Primary; training on 2--4 \\
AB07 & 0--1 (level walking) & 95 & 56,297 & Frozen-model control \\
AB09 & 0--1 (level walking) & 120 & 67,545 & Replication \\
AB10 & 0--1 (level walking) & 87 & 48,130 & Replication \\
AB11 & 0--1 (level walking) & 97 & 52,026 & Replication \\
AB12 & 0--1 (level walking) & 94 & 43,892 & Replication \\
AB13 & 0--1 (level walking) & 100 & 51,106 & Replication \\
\hline
Total & & 690 & 367,998 & Leave-one-subject-out \\
\hline
\end{tabular}
\end{table}
"""
lines[i + 1:i + 1] = block.split("\n")
io.open(P, "w", encoding="utf-8", newline="\n").write("\n".join(lines))
print("inserted after line", i + 1)
