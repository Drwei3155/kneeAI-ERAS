#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_cjter_order.py — 修正 main_CJTER 结果节的顺序错位
================================================================================
问题: 结果节中 "\subsection{体型敏感性分析结果}" 是空标题, 其正文被误放在
      GRF 小节之后; 于是 GRF 小节标题下混入了体型敏感性内容。
修法: 把体型敏感性正文移到其标题正下方, 并从 GRF 小节中移除。
另: 结果节缺少 GRF 验证的方法学交代, 方法节也没有对应小节 — 一并在方法节补上。
"""
import io, os, sys

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese\main_CJTER.tex"
t = io.open(P, encoding="utf-8", newline="").read()

mis = 0

# ── 1. 取出被放错位置的体型敏感性正文 ───────────────────────────────────────
SENS_START = "物理模型（无GBM校正）对体型变化呈中等敏感性。"
i = t.find(SENS_START)
if i < 0:
    print("!! 未找到体型敏感性正文"); sys.exit(1)
j = t.find("\n", i)
SENS = t[i:j].strip()
# 连同其后的空行一起删除
t = t[:i] + t[j:].lstrip("\r\n")
print("已摘出体型敏感性正文 (%d 字)" % len(SENS))

# ── 2. 放到 "\subsection{体型敏感性分析结果}" 正下方 ─────────────────────────
HEAD = "\\subsection{体型敏感性分析结果}"
k = t.find(HEAD)
if k < 0:
    print("!! 未找到体型敏感性标题"); sys.exit(1)
k_end = t.find("\n", k)
ins = "\n\n" + SENS
t = t[:k_end] + ins + t[k_end:]
print("已置于标题正下方")

# ── 3. 方法节补 GRF 验证小节 (置于 "消融设计" 之前) ───────────────────────────
GRF_METHOD = (
 "\\subsection{GRF 估计验证}\n\n"
 "由于 AddBiomechanics 数据集在仪器化跑台上采集，b3d 文件中记录了实测地面反作用力（GRF）。"
 "为验证管线的运动学 GRF 估计——在缺少视频关键点或步态分期标签时该估计采用模板驱动方法——"
 "我们把引擎估算的垂直 GRF 与实测垂直 GRF 逐帧比较。实测垂直 GRF 取自 b3d 格式保存的足地接触力"
 "（双足求和、垂直分量），读取使用 nimblephysics 库\\cite{werling2023}。一致性以峰值 GRF 比（估计/实测）、"
 "池化帧级 Pearson 相关以及以体重百分比（\\%BW）表示的 RMSE 量化。该分析对 AB06（97 个平地步行 trial）"
 "与 AB07（95 个 trial）分别进行。\n\n"
 "需要说明的是，矢状面力矩平衡所需的 GRF 并未被测量；在缺少测力台数据时，管线以一个按体重缩放的"
 "周期性波形近似它。由于步态分期标签未在管线中传递，引擎中按相位条件化的若干波形变体并未被触达，"
 "实际执行的是后备路径：一个角频率固定为 $2\\pi/100$ \\textbf{帧}的正弦波，按体重与一个经验峰值因子缩放。"
 "该波形的周期由帧数而非受试者的步态周期决定，且其幅值恒为正——即支撑相与摆动相施加了相同的载荷，"
 "而摆动相的真实垂直 GRF 按定义为零。这是对模型载荷输入的显式简化，也是讨论中"
 "“统计悖论与操作边界”一节的对象。\n\n"
)
ANCHOR = "\\subsection{消融设计：分离物理与学习成分的贡献}"
if ANCHOR in t:
    t = t.replace(ANCHOR, GRF_METHOD + ANCHOR, 1)
    print("方法节已补 GRF 估计验证小节")
else:
    print("!! 未找到消融设计锚点"); mis += 1

io.open(P, "w", encoding="utf-8", newline="").write(t)

# ── 验证 ─────────────────────────────────────────────────────────────────────
import re
t2 = io.open(P, encoding="utf-8", newline="").read()
print("\n--- 验证 ---")
lines = t2.split("\n")
LEVEL = {"section": 0, "subsection": 1, "subsubsection": 2}
empty = 0
for idx, ln in enumerate(lines):
    m = re.match(r"\s*\\(subsection|subsubsection|section)\*?\{", ln)
    if m:
        lv = LEVEL[m.group(1)]
        nxt = [x for x in lines[idx + 1:idx + 4] if x.strip()]
        if nxt:
            m2 = re.match(r"\s*\\(subsection|subsubsection|section)\*?\{", nxt[0])
            if m2 and LEVEL[m2.group(1)] <= lv:
                print("  [!] 仍有空小节 @L%d: %s" % (idx + 1, ln.strip()))
                empty += 1
print("  空小节: %d" % empty)
print("  体型敏感性正文紧跟标题: %s" % (SENS[:20] in t2.split(HEAD)[1][:80]))
print("  结果节 GRF 小节已无体型内容: %s" % (SENS[:20] not in t2.split("\\subsection{地面反作用力估计与跑台实测对照}")[1].split("\\subsection")[0]))
sys.exit(1 if (mis or empty) else 0)
