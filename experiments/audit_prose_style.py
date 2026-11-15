# -*- coding: utf-8 -*-
"""
测量正文的"AI 文体"特征指标。

关注的标记（学术写作中与 LLM 生成高度相关的模式）：
  * 破折号 (---) 密度
  * 平均句长与句长方差（AI 文本句长趋于均匀）
  * "not X, but Y" 对偶结构
  * 三段式枚举 (First/Second/Third)
  * 空洞过渡语 (It is worth noting / Notably / Importantly / In this context)
  * 抽象名词化 (the reduction of / the presence of / the absence of)
  * 报道动词堆叠 (indicate/suggest/demonstrate/reveal/underscore/highlight)
  * 分号连接的平行从句
"""
import re
import statistics
from pathlib import Path

P = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")
raw = P.read_text(encoding="utf-8")

# 只取正文：从 Introduction 到 Conclusion 之前
body = raw.split(r"\section{Introduction}")[1].split(r"\section*{Conclusion}")[0]
# 去掉 LaTeX 命令但保留文字
txt = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?(\{[^{}]*\})?", " ", body)
txt = re.sub(r"[{}$\\]", " ", txt)
txt = re.sub(r"\s+", " ", txt)

sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", txt) if len(s.split()) > 3]
wl = [len(s.split()) for s in sentences]
words = len(txt.split())

print("=" * 78)
print("文体特征测量（正文，约 %d 词，%d 句）" % (words, len(sentences)))
print("=" * 78)
print("  平均句长        : %.1f 词" % statistics.mean(wl))
print("  句长中位数      : %.1f 词" % statistics.median(wl))
print("  句长标准差      : %.1f  （越低越均匀；AI 文本常小于 12）" % statistics.pstdev(wl))
print("  最长句          : %d 词" % max(wl))
print("  超过 45 词的句子: %d 句 (%.0f%%)" % (sum(1 for x in wl if x > 45),
                                              100 * sum(1 for x in wl if x > 45) / len(wl)))

emdash = len(re.findall(r"---", body))
semi = len(re.findall(r";", body))
print("\n  破折号 (---)    : %d 处   （每千词 %.1f）" % (emdash, emdash / words * 1000))
print("  分号 ';'        : %d 处   （每千词 %.1f）" % (semi, semi / words * 1000))

patterns = {
    "not X, but Y 对偶": r"\bnot\b[^.;]{5,80}?\bbut\b",
    "It is worth noting": r"[Ii]t is worth (?:noting|emphasi[sz]ing)",
    "Notably/Importantly": r"\b(?:Notably|Importantly|Crucially)\b",
    "In this context": r"\bIn this (?:context|regard)\b",
    "Taken together": r"\bTaken together\b",
    "To our knowledge": r"\bTo our knowledge\b",
    "This (is|indicates)": r"\bThis (?:is|indicates|suggests|shows)\b",
}
print("\n  --- 结构/过渡语频次 ---")
for name, pat in patterns.items():
    n = len(re.findall(pat, txt))
    print("  %-24s %3d  （每千词 %.1f）" % (name, n, n / words * 1000))

verbs = ["indicate", "suggest", "demonstrate", "reveal", "underscore", "highlight",
         "elucidate", "delineate", "reflect", "capture"]
print("\n  --- 报道/解释动词 ---")
tot = 0
for v in verbs:
    n = len(re.findall(r"\b" + v + r"\w*\b", txt, re.I))
    tot += n
    if n:
        print("    %-12s %3d" % (v, n))
print("    %-12s %3d  （每千词 %.1f）" % ("合计", tot, tot / words * 1000))

nom = len(re.findall(r"\bthe (?:reduction|presence|absence|extent|degree|magnitude|combination) of\b", txt))
print("\n  --- 名词化 ---")
print("    'the X of' 型     %3d  （每千词 %.1f）" % (nom, nom / words * 1000))

print("\n  --- 枚举结构 ---")
for k in ["First", "Second", "Third", "Fourth"]:
    print("    %-8s %3d" % (k, len(re.findall(r"\b" + k + r"\b", txt))))

print("\n" + "=" * 78)
print("最长的 5 个句子（检查是否过度堆叠）")
print("=" * 78)
for s in sorted(sentences, key=lambda x: -len(x.split()))[:5]:
    print("  [%d 词] %s…" % (len(s.split()), s[:230]))
