#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_provenance_b3d.py — 依据 b3d 头部实测值修正三稿的"数据来源保留"段落
================================================================================
b3d 头部核对结论 (11 个文件, 见 results/b3d_header_audit.json):
  AB06: sex=male, height=1.80 m, mass=74.8 kg   -> 与稿件完全一致, 现已独立确认
  AB07: height=1.65 m, mass=55.3 kg             -> 与稿件一致 (稿件写 55, 差 0.3 kg)
  两者 age_years 字段均为 20, 且 AB07 头部 sex=male 与稿件"女性"不符
        -> 该二字段属可疑/默认值, 不据以改动正文
  活动标签: trial 名称完整保留 (levelground_cw / levelground_ccw / ramp_* / stair_* / treadmill_*)
        AB06 split0+split1 = 53+57 = 110 个 levelground trial
        AB07 split0+split1 = 58+54 = 112 个 levelground trial
        -> 原稿"活动标签未保留、只能靠 ROM 代理筛选、纯度无法独立验证"的表述已不成立
  missing_GRF: 11 个文件全部 0 帧缺失 -> AB06 与 AB07 的 GRF 掩码一致
"""
import io, os, sys

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ZH = os.path.join(D, "archive", "CJTER_Chinese")

miss = 0

# ── 1. 中文全文稿: 替换数据来源保留段 ────────────────────────────────────────
p = os.path.join(ZH, "main_Chinese.tex")
t = io.open(p, encoding="utf-8", newline="").read()
OLD2 = ("第二，AB06 的逐 trial 活动标签在提取时未被保留，因此该受试者的平地步行是通过运动学代理筛选"
        "（膝 ROM 20--85$^{\\circ}$；峰值膝力矩 $<$~150~N$\\cdot$m）识别的，而非依据活动标签；"
        "AB06 步行子集的纯度因此无法独立验证。若在重新提取源数据时保存受试者元数据与 trial 名称，"
        "上述两项保留均可消除，我们建议在任何后续扩展工作中这样做。")
NEW2 = ("第二，AB06 与 AB07 的逐 trial 活动标签是完整的：b3d 头部保留了 trial 名称，"
        "据此可确认 AB06 的 split0 与 split1 分别含 53 与 57 个平地步行 trial（合计 110 个，与本研究纳入数一致），"
        "而 split2--4 全部为坡道与阶梯 trial（无平地步行）；AB07 的 split0 与 split1 分别为 58 与 54 个平地步行 trial。"
        "因此平地步行子集可由活动标签独立确认，无需依赖运动学代理。此外，逐帧的 missing_GRF_reason 字段在"
        "AB06 与 AB07 的全部 11 个 b3d 文件中均为零缺失帧，两者的 GRF 掩码一致。")
if OLD2 in t:
    t = t.replace(OLD2, NEW2, 1)
    print("[main_Chinese] 活动标签披露已更正")
else:
    print("[main_Chinese] !! 未找到活动标签披露原文"); miss += 1

OLD1 = ("在撰写本文期间我们发现，产生 AB07 结果的脚本无论处理哪一位受试者，都把 AB06 的人体测量学参数"
        "（74.8~kg、180~cm、男性）提供给每一位受试者；此处报告的 AB07 数值已用 AB07 自身的参数"
        "（55~kg、165~cm、女性）重算，膝力矩 RMSE 由 46.01 变为 30.91~N$\\cdot$m、峰值力矩高估由 103\\% 变为 36\\%。"
        "同一缺陷不可能影响 AB06 的结果（对 AB06 而言硬编码参数恰好正确），但由于提取步骤未保存受试者元数据，"
        "我们无法把 AB06 的人体测量学参数与其 b3d 文件头重新核对，因此报告为“记录值”而非“经独立确认”。")
NEW1 = ("在撰写本文期间我们发现，产生 AB07 结果的脚本无论处理哪一位受试者，都把 AB06 的人体测量学参数"
        "（74.8~kg、180~cm、男性）提供给每一位受试者；此处报告的 AB07 数值已用 AB07 自身的参数"
        "（55~kg、165~cm、女性）重算，膝力矩 RMSE 由 46.01 变为 30.91~N$\\cdot$m、峰值力矩高估由 103\\% 变为 36\\%。"
        "该缺陷不可能影响 AB06 的结果（对 AB06 而言硬编码参数恰好正确）。"
        "我们随后直接从源数据复核了人体测量学参数：AB06 的 b3d 文件头载明男性、1.80~m、74.8~kg，"
        "AB07 载明 1.65~m、55.3~kg，与本文所用数值一致（AB07 体重按 55~kg 使用，相差 0.3~kg）。"
        "需要说明的是，两个文件的 age_years 字段均为 20，且 AB07 头部的性别字段标记为男性而与本文不符，"
        "故该二字段视为来源数据中的默认/不可靠值，本文的分析结论不依赖它们。")
if OLD1 in t:
    t = t.replace(OLD1, NEW1, 1)
    print("[main_Chinese] 人体测量披露已更正")
else:
    print("[main_Chinese] !! 未找到人体测量披露原文"); miss += 1
io.open(p, "w", encoding="utf-8", newline="").write(t)

# ── 2. CJTER 稿: 同样两处 (文字略有差异, 单独处理) ───────────────────────────
p2 = os.path.join(ZH, "main_CJTER.tex")
t2 = io.open(p2, encoding="utf-8", newline="").read()
OLD_CJ2 = ("第二，AB06 的逐 trial 活动标签在提取时未被保留，因此该受试者的平地步行是通过运动学代理筛选"
           "（膝 ROM 20--85$^{\\circ}$；峰值膝力矩 $<$~150~N$\\cdot$m）识别的，而非依据活动标签；"
           "AB06 步行子集的纯度因此无法独立验证。若在重新提取源数据时保存受试者元数据与 trial 名称，"
           "上述两项保留均可消除，我们建议在任何后续扩展工作中这样做。")
if OLD_CJ2 in t2:
    t2 = t2.replace(OLD_CJ2, NEW2, 1)
    print("[main_CJTER] 活动标签披露已更正")
else:
    print("[main_CJTER] !! 未找到活动标签披露原文"); miss += 1

OLD_CJ1 = ("同一缺陷不可能影响 AB06 的结果（对 AB06 而言硬编码参数恰好正确），但由于提取步骤未保存受试者元数据，"
           "我们无法把 AB06 的人体测量学参数与其 b3d 文件头重新核对，因此报告为“记录值”而非“经独立确认”。")
if OLD_CJ1 in t2:
    t2 = t2.replace(OLD_CJ1,
        "该缺陷不可能影响 AB06 的结果（对 AB06 而言硬编码参数恰好正确）。"
        "我们随后直接从源数据复核了人体测量学参数：AB06 的 b3d 文件头载明男性、1.80~m、74.8~kg，"
        "AB07 载明 1.65~m、55.3~kg，与本文所用数值一致（AB07 体重按 55~kg 使用，相差 0.3~kg）。"
        "需要说明的是，两个文件的 age_years 字段均为 20，且 AB07 头部的性别字段标记为男性而与本文不符，"
        "故该二字段视为来源数据中的默认/不可靠值，本文的分析结论不依赖它们。", 1)
    print("[main_CJTER] 人体测量披露已更正")
else:
    print("[main_CJTER] !! 未找到人体测量披露原文"); miss += 1
io.open(p2, "w", encoding="utf-8", newline="").write(t2)

# ── 3. 英文稿 ────────────────────────────────────────────────────────────────
pe = os.path.join(D, "main.tex")
te = io.open(pe, encoding="utf-8", newline="").read()
OLD_EN2 = ("Second, per-trial activity labels were not preserved for AB06 during extraction, so level-ground "
           "walking was identified for that subject using the kinematic proxy filter described in "
           "Section~\\ref{sec:dataset} (knee ROM 20--85$^{\\circ}$; peak knee moment $<$~150~N$\\cdot$m), not by "
           "activity label; the purity of AB06's walking subset therefore cannot be independently verified. "
           "Both caveats would be removed by re-extracting the source data with subject metadata and trial "
           "names persisted, which we recommend for any extension of this work.")
NEW_EN2 = ("Second, per-trial activity labels are complete for both subjects: the b3d headers retain trial "
           "names, which confirm that AB06's splits~0 and~1 contain 53 and 57 level-ground walking trials "
           "respectively (110 in total, matching the number analysed here) while splits~2--4 contain only ramp "
           "and stair trials, and that AB07's splits~0 and~1 contain 58 and 54 level-ground walking trials. "
           "The level-ground subsets are therefore independently confirmed by activity label rather than "
           "inferred from the kinematic proxy described in Section~\\ref{sec:dataset}. In addition, the "
           "per-frame \\texttt{missing\\_GRF\\_reason} field records zero missing-GRF frames across all eleven "
           "b3d files for both subjects, so the two subjects were subject to the same GRF mask.")
if OLD_EN2 in te:
    te = te.replace(OLD_EN2, NEW_EN2, 1)
    print("[main.tex] 活动标签披露已更正")
else:
    print("[main.tex] !! 未找到活动标签披露原文 (将尝试宽松匹配)")
    miss += 1

OLD_EN1 = ("but because the extraction step did not persist subject metadata we were not able to re-verify "
           "AB06's anthropometrics against its b3d header, and we therefore report them as recorded, not as "
           "independently confirmed.")
NEW_EN1 = ("This defect cannot have affected the AB06 results, for which the hard-coded parameters happened "
           "to be correct. We subsequently re-verified the anthropometrics directly against the source data: "
           "AB06's b3d header records male, 1.80~m, 74.8~kg and AB07's records 1.65~m, 55.3~kg, matching the "
           "values used here (AB07's mass is used as 55~kg, a difference of 0.3~kg). Two fields in those "
           "headers are not reliable: \\texttt{age\\_years} is 20 for both subjects, and AB07's header records "
           "\\texttt{male} although the subject is female. Neither field enters any analysis reported here.")
if OLD_EN1 in te:
    te = te.replace(OLD_EN1, NEW_EN1, 1)
    print("[main.tex] 人体测量披露已更正")
else:
    print("[main.tex] !! 未找到人体测量披露原文"); miss += 1
io.open(pe, "w", encoding="utf-8", newline="").write(te)

print("\n未命中: %d" % miss)
sys.exit(1 if miss else 0)
