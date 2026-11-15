#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_cn_gaps.py — 补齐往返核验发现的 3 处缺口
================================================================================
1. main_Chinese: 增补逐 trial **绝对** Bland-Altman 偏倚 13.93 ± 8.12 N·m
   (英文 L188 第四点, 中文此前只写了有符号偏倚 3.81 ± 15.72)
2. main_Chinese: 增补校正后峰值力矩误差方向反转的定量描述
   (AB06: +87% 高估 -> -26.4% 低估; 55.9 vs 75.9 N·m)
3. main_CJTER: 增补数据来源保留 (AB07 参数缺陷披露), 与英文稿 §4.6 一致
"""
import io, os, sys

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"


def patch(fn, pairs, required=True):
    p = os.path.join(D, fn)
    t = io.open(p, encoding="utf-8", newline="").read()
    done, miss = 0, []
    for old, new in pairs:
        if old in t:
            t = t.replace(old, new, 1)
            done += 1
        else:
            miss.append(old[:60])
    io.open(p, "w", encoding="utf-8", newline="").write(t)
    print("== %s ==  命中 %d/%d" % (fn, done, len(pairs)))
    for m in miss:
        print("   未命中 -> %s" % m)
    return len(miss)


# ── main_Chinese 两处 ────────────────────────────────────────────────────────
zh = [
 # (1) 绝对偏倚
 ("逐trial均值偏倚 3.81~±~15.72~N·m。相应的一致性指标分布见",
  "逐trial均值偏倚 3.81~±~15.72~N·m（逐trial 绝对偏倚 13.93~±~8.12~N·m；两者量化的是不同对象，均一并报告）。相应的一致性指标分布见"),

 # (2) 峰值误差方向反转 — 锚在"高估程度受试者特异, 证实幅值标定"
 ("高估程度受试者特异，证实幅值标定具有根本性受试者特异性\\cite{lloyd2003emg}。",
  "高估程度受试者特异，证实幅值标定具有根本性受试者特异性\\cite{lloyd2003emg}。"
  "此外，峰值力矩误差的方向在校正后发生了反转：未校正物理模型高估 trial 峰值膝伸展力矩 87\\%"
  "（142.3 vs.\\ 75.9~N·m），而经 GBM 校正的管线转为低估 26.4\\%（55.9 vs.\\ 75.9~N·m）。"),
]

# ── main_CJTER 一处: 数据来源保留 ────────────────────────────────────────────
# 锚点: "其他局限性" 小节末尾 (以该小节最后一句为界), 其后插入新的保留段落
cj = [
 ("并将在无标记部署阶段改用基于视频关键点的牛顿COM法GRF估算进一步缓解。",
  "并将在无标记部署阶段改用基于视频关键点的牛顿COM法GRF估算进一步缓解。"),
]

miss = 0
miss += patch("main_Chinese.tex", zh)

# main_CJTER: 用"第六，当前基于矢状面标记点动捕"整句作为锚点插入其后
p = os.path.join(D, "main_CJTER.tex")
t = io.open(p, encoding="utf-8", newline="").read()
anchor = "第六，当前基于矢状面标记点动捕，扩展至额状面和无标记姿态估计仍有待研究。"
add = (
 "\n\n\\noindent 我们还必须记录两项数据来源方面的保留。第一，各受试者所用的人体测量学参数取自 b3d 文件"
 "提取过程中记录的数值，而非从 b3d 元数据重新读取，因为本研究的提取步骤未保存受试者信息文件。"
 "在撰写本文期间我们发现，产生 AB07 结果的脚本无论处理哪一位受试者，都把 AB06 的人体测量学参数"
 "（74.8~kg、180~cm、男性）提供给每一位受试者；此处报告的 AB07 数值已用 AB07 自身的参数"
 "（55~kg、165~cm、女性）重算，膝力矩 RMSE 由 46.01 变为 30.91~N$\\cdot$m、峰值力矩高估由 103\\% 变为 36\\%。"
 "同一缺陷不可能影响 AB06 的结果（对 AB06 而言硬编码参数恰好正确），但由于提取步骤未保存受试者元数据，"
 "我们无法把 AB06 的人体测量学参数与其 b3d 文件头重新核对，因此报告为“记录值”而非“经独立确认”。"
 "第二，AB06 的逐 trial 活动标签在提取时未被保留，因此该受试者的平地步行是通过运动学代理筛选"
 "（膝 ROM 20--85$^{\\circ}$；峰值膝力矩 $<$~150~N$\\cdot$m）识别的，而非依据活动标签；"
 "AB06 步行子集的纯度因此无法独立验证。若在重新提取源数据时保存受试者元数据与 trial 名称，"
 "上述两项保留均可消除，我们建议在任何后续扩展工作中这样做。"
)
if anchor in t:
    t = t.replace(anchor, anchor + add, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(t)
    print("== main_CJTER.tex ==  数据来源保留已插入")
else:
    print("== main_CJTER.tex ==  未找到锚点!")
    miss += 1

print("\n合计未命中: %d" % miss)
sys.exit(1 if miss else 0)
