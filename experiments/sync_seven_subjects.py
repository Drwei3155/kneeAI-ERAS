# -*- coding: utf-8 -*-
"""
修正主文四处仍停留在"两例"的表述，使之与七例分析一致。

这些是数据扩展后遗漏的同步，不是新发现的问题：
  L91  受试者筛选说明写的是 "Neither subject (AB06, AB07)… only these two were downloaded"
  L93  方法只介绍了 AB06 与 AB07，未提及 AB09--AB13
  L296 局限性仍写 "primarily evaluated a single subject… a second subject"
  L310 说人体测量"取自提取产物而非 b3d 元数据"——对 AB09--AB13 已不成立
       （这五例的 sex/age 直接读自 b3d 头部）
"""
import shutil
from pathlib import Path

M = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex")
shutil.copy2(M, M.with_suffix(".tex.bak_before_seven_sync"))
m = M.read_text(encoding="utf-8")

E = [
 # 1) 筛选说明：两例 -> 七例（更短）
 ("Neither subject (AB06, AB07) was screened on gait characteristics, model fit, or outcome: "
  "both were taken as they appeared in the release, and only these two were downloaded, so the "
  "sample is arbitrary rather than representative.",
  "None of the seven subjects was screened on gait characteristics, model fit, or outcome; they "
  "were taken in archive order, so the sample is arbitrary rather than representative.",
  "L91 筛选说明"),

 # 2) 方法：补入五例新受试者
 ("These findings are discussed in Section~\\ref{sec:crosssubject} alongside the AB06 comparison "
  "(Table~\\ref{tab:validation}).",
  "These findings are discussed in Section~\\ref{sec:crosssubject} alongside the AB06 comparison "
  "(Table~\\ref{tab:validation}). Five further subjects (AB09--AB13; 498 level-ground trials after "
  "the same filtering) were added for the replication reported in Supplementary Section~S10, each "
  "with its own anthropometrics and with sex and age read from the \\texttt{b3d} header.",
  "L93 补五例新受试者"),

 # 3) 局限性：单例 + 第二例 -> 单例 + 六例
 ("First, this study primarily evaluated a single subject (AB06) with GBM correction, and assessed "
  "cross-subject generalisability on a second subject (AB07: female, 55~kg, 1.65~m, 95 level-ground "
  "walking trials from splits~0+1, 56,297 frames) using the physical model without GBM correction "
  "(Table~\\ref{tab:validation}).",
  "First, the GBM-corrected pipeline was evaluated on a single subject (AB06), and the correction's "
  "transfer was tested on six further subjects (AB07 and AB09--AB13; 593 level-ground trials; "
  "Table~\\ref{tab:validation} and Supplementary Section~S10).",
  "L296 局限性"),

 # 4) 数据来源说明：限定为 AB06/AB07，并说明新受试者来自头部
 ("First, the anthropometric parameters were taken from values recorded during extraction rather "
  "than re-read from b3d metadata.",
  "First, for AB06 and AB07 the anthropometric parameters were taken from values recorded during "
  "extraction rather than re-read from \\texttt{b3d} metadata; for AB09--AB13 sex and age were read "
  "directly from the \\texttt{b3d} header, because the extraction step does not persist them.",
  "L310 人体测量来源"),
]

print("=" * 92)
print("SEVEN-SUBJECT SYNC (methods / limitations / provenance)")
print("=" * 92)
tot = 0
for old, new, lab in E:
    n = m.count(old)
    if n != 1:
        print("  [SKIP] %-22s found %d" % (lab, n))
        continue
    d = len(new.split()) - len(old.split())
    tot += d
    m = m.replace(old, new)
    print("  [ OK ] %-22s %+4d words" % (lab, d))

M.write_text(m, encoding="utf-8")
print("-" * 92)
print("  net %+d words" % tot)
