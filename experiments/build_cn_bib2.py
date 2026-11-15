#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_cn_bib2.py — 第二批: 补插剩余引用, 使 43 条文献全部被引用
================================================================================
第一批已插入 27 个键. 本批处理剩余 16 个:
  chen2020koaprevalence, liao2023epidemiology, moon2016tka, navandar2020aclbarriers,
  chen2024aclsurvey, zhao2023smartphone, li2022wechat, thai2026smartphone,
  uhlrich2023opencap, gilon2026opencapmonocular, magruder2026chairrise,
  winter2009biomechanics, perry2010gait, narici1992pcsa, patoz2021grf, grindem2016rts
每处均对应英文稿中相同论述位置的 \\cite.
"""
import io, os, sys

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"
SRC = os.path.join(D, "main_Chinese.tex")
C = lambda *k: "\\cite{" + ", ".join(k) + "}"

RULES = [
 # ── 引言: 中国流行病学 (英文 L79 chen2020koaprevalence / liao2023epidemiology) ──
 ("需要手术干预的膝关节病变——特别是全膝关节置换术（TKA）和前交叉韧带重建术（ACLR）——每年影响全球数百万患者，",
  "需要手术干预的膝关节病变——特别是全膝关节置换术（TKA）和前交叉韧带重建术（ACLR）——每年影响全球数百万患者；在中国，有症状的膝骨关节炎约影响 14.6\\% 的成年人口"
  + C("chen2020koaprevalence") + "，TKA 手术量在过去十年持续增长" + C("liao2023epidemiology") + "，"),

 # ── 引言: 术后肌力时程 meta 分析 (英文 L79 moon2016tka) ──
 ("但术后 6~月时相对健康成人仍存在约 43\\% 的持续缺损" + C("bade2010tka") + "。",
  "但术后 6~月时相对健康成人仍存在约 43\\% 的持续缺损" + C("bade2010tka") + "；一项针对股四头肌与腘绳肌系列测量的 meta 分析亦印证了这一时程"
  + C("moon2016tka") + "。"),

 # ── 引言: 康复依从性障碍与中国 ACL 调查 (英文 L79) ──
 ("准确、可及且可重复的膝肌力量化对于指导康复进展、告知重返活动决策和监测长期功能恢复至关重要。",
  "准确、可及且可重复的膝肌力量化对于指导康复进展、告知重返活动决策和监测长期功能恢复至关重要，而这一需求在各医疗体系中均存在落实障碍"
  + C("navandar2020aclbarriers") + "，在基层环境中尤为突出" + C("chen2024aclsurvey") + "。"),

 # ── 引言: 远程康复 (英文 L81 zhao2023smartphone / li2022wechat) ──
 ("这些资源密集型要求在社区和基层医疗环境中造成了关键缺口，而绝大多数术后康复正是在这些环境中进行的。",
  "这些资源密集型要求在社区和基层医疗环境中造成了关键缺口，而绝大多数术后康复正是在这些环境中进行的。基于智能手机的远程康复已显示出在 TKA 术后取得与面对面诊疗相当结局的潜力"
  + C("zhao2023smartphone") + "，基于微信的远程康复在中国医疗场景中亦在积极探索" + C("li2022wechat")
  + "；不过这些平台主要传递训练内容与依从性信息，本身并不提供客观的肌力测量，因此无法替代定量的肌力评估。"),

 # ── 引言: 无标记/智能手机管线进展 (英文 L83 thai/uhlrich/gilon/magruder) ──
 ("然而，这种\"运动学$\\to$肌力\"管线的端到端有效性尚未得到系统表征。",
  "近期已有若干无标记或智能手机管线在向关节力矩层面推进：基于智能手机的步态评估可捕捉 TKA 术后的功能恢复，但仅输出时空步态参数、不推导关节力矩"
  + C("thai2026smartphone") + "；无标记管线已可由视频驱动完整的步态肌肉骨骼仿真" + C("uhlrich2023opencap")
  + "；OpenCap Monocular 进一步将这一能力扩展到单目视频，并报告坐立起身时膝伸展力矩的估算精度达 $r^{2}$~=~0.64"
  + C("gilon2026opencapmonocular") + "；OpenCap 导出的坐立起身力矩亦与 MRI 测得的股四头肌体积和质量指标相关（$r$~=~0.77）"
  + C("magruder2026chairrise") + "。然而，这种\"运动学$\\to$肌力\"管线的端到端有效性尚未得到系统表征。"),

 # ── 2.1 数据集: 步态生物力学常模 (英文 L95 winter/perry) ──
 ("经过基于活动的筛选（膝 ROM 20°--85°，峰值膝力矩 $<$~150~N·m）后，",
  "经过基于活动的筛选（膝 ROM 20°--85°，峰值膝力矩 $<$~150~N·m，与平地步行生物力学常模一致"
  + C("winter2009biomechanics", "perry2010gait") + "）后，"),

 # ── 2.2 管线: PCSA 与特异张力取值依据 (英文 L114 narici1992pcsa) ──
 ("肌肉生理横截面积（PCSA）通过去脂解剖横截面积（ACSA）模型估算，",
  "肌肉生理横截面积（PCSA）通过去脂解剖横截面积（ACSA）模型估算，股四头肌取 25~N/cm$^{2}$ 的比张力——依据体内 MRI 估计"
  + C("narici1992pcsa") + "，而非自主激活估计所得的 30~N/cm$^{2}$" + C("erskine2009specific") + "；该取值影响绝对幅值而不影响本研究的相对结论，"),

 # ── 2.2 管线: 肌力评估框架 (英文 L116) ──
 ("遵循 Liu 等人（2025）描述的临床肌力评估框架" + C("liu2025normative") + "。",
  "遵循 Liu 等人（2025）描述的临床肌力评估框架" + C("liu2025normative") + "。本管线无法识别受试者特异的模型参数"
  + C("buchanan2004estimation", "sartori2012emg") + "：模型由文献来源的肌肉结构与人体测量回归参数化，而非由动捕数据本身辨识。"),

 # ── 2.3 Tier 1: 膝关节 ROM 常模 (英文 L120 perry/winter) ──
 ("Tier~1 评估 BiomechEngine 应用的信号处理操作是否对运动学输入引入可测量的失真。",
  "Tier~1 评估 BiomechEngine 应用的信号处理操作是否对运动学输入引入可测量的失真。所用滤波设置位于平地步行矢状面膝关节活动度常模区间内（60°--70°；"
  + C("perry2010gait") + "），并已在既往运动学滤波验证研究中被采用" + C("winter2009biomechanics") + "。"),

 # ── 3.6/4.3 统计悖论: GRF 参照对照 (英文 L312 patoz2021grf) ──
 ("对 AB06，估计的平均峰值垂直 GRF 为 847.5~N，实测为 934.9~N（逐 trial 估计/实测峰值比均值 0.92，即峰值幅值低估约 8\\%），池化帧级 Pearson 相关 $r$~=~0.016，RMSE 为体重的 38.7\\%。",
  "对 AB06，估计的平均峰值垂直 GRF 为 847.5~N，实测为 934.9~N（逐 trial 估计/实测峰值比均值 0.92，即峰值幅值低估约 8\\%），池化帧级 Pearson 相关 $r$~=~0.016，RMSE 为体重的 38.7\\%——而同类验证研究中报告的误差通常不超过体重的 6.5\\%"
  + C("patoz2021grf") + "，即本管线的 GRF 误差比已发表方法高出一个量级。"),

 # ── 4.x 未来方向: 重返活动决策 (英文 L325 grindem2016rts) ──
 ("TKA 和 ACLR 术后患者的前瞻性验证对确立临床准确性至关重要。",
  "TKA 和 ACLR 术后患者的前瞻性验证对确立临床准确性至关重要。在临床落地路径上，衍生指数有望用于肢体对称性筛查以支持重返活动决策"
  + C("grindem2016rts") + "，并用于术后肌力恢复的纵向监测" + C("bade2010tka") + "；在当前阶段，这些用途仍属设想而非已验证的能力。"),
]


def main():
    t = io.open(SRC, encoding="utf-8", newline="").read()
    applied, missed = 0, []
    for old, new in RULES:
        if old in t:
            t = t.replace(old, new, 1)
            applied += 1
        else:
            missed.append((old[:70], "OLD 未命中"))
    print("第二批: 命中 %d / %d" % (applied, len(RULES)))
    for m, _ in missed:
        print("   未命中 ->", m)

    io.open(SRC, "w", encoding="utf-8", newline="").write(t)

    import re
    t2 = io.open(SRC, encoding="utf-8", newline="").read()
    cites = re.findall(r"\\cite[a-z]*\{([^}]*)\}", t2)
    keys = set()
    for c in cites:
        keys |= {x.strip() for x in c.split(",")}
    bib = set(re.findall(r"\\bibitem\{([^}]*)\}", t2))
    print()
    print("\\cite 调用 %d 处; 唯一键 %d; bibitem %d" % (len(cites), len(keys), len(bib)))
    print("  引用未定义:", sorted(keys - bib) or "无")
    print("  定义未引用:", sorted(bib - keys) or "无")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
