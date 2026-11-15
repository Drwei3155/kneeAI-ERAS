# -*- coding: utf-8 -*-
"""batchA_supp_layout2.py — 其余长路径转 \path；宽表缩列距"""
import io
import re

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\supplementary\supplementary.tex"
t = io.open(P, encoding="utf-8").read()

# 1) 把所有含路径特征的 \texttt{...} 转为 \path{...}（下划线反斜杠去掉）
def repl(m):
    s = m.group(1)
    if any(k in s for k in ("experiments/", ".py", ".json", ".pkl", ".md", ".txt")):
        return "\\path{" + s.replace("\\_", "_") + "}"
    return m.group(0)

before = len(re.findall(r"\\texttt\{[^}]*\}", t))
t2 = re.sub(r"\\texttt\{([^}]*)\}", repl, t)
converted = [m for m in re.finditer(r"\\path\{([^}]*)\}", t2)]
print("texttt blocks before:", before, "| path blocks now:", len(converted))
t = t2

# 2) 七例宽表：缩小列距
old = "\\label{tab:seven}\n\\small\n\\begin{tabular}{lrrrrrrrrrr}"
new = "\\label{tab:seven}\n\\small\n\\setlength{\\tabcolsep}{3pt}\n\\begin{tabular}{lrrrrrrrrrr}"
print("table:", t.count(old))
assert t.count(old) == 1
t = t.replace(old, new)

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("ok")
