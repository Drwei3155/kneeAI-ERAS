#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_cn_bib.py — 为 main_Chinese.tex 补齐参考文献表并插入引用
================================================================================
背景: main_Chinese.tex 是英文稿 main.tex 的中文译本, 但完全没有 \\cite 调用与
      参考文献表 (0 条), 正文一律以"（Ryan~2024；Kurtz~2007）"这类叙述式引用
      标注. 本脚本:
        1. 生成 GB/T 7714 格式的 43 条参考文献 (与英文 main.bbl 的 43 个键一一对应,
           已有 CJTER 中文条目的直接复用其文本, 保证三稿文献一致);
        2. 把正文中的叙述式引用转成 \\cite;
        3. 补插英文稿中属于同一论述、但中文稿遗漏的引用;
        4. 追加 thebibliography 环境.
键名与英文稿完全一致, 以便三份稿件互相对照.
"""
import io, os, re

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"
SRC = os.path.join(D, "main_Chinese.tex")
BAK = os.path.join(D, "main_Chinese.tex.bak_before_bib")

# ─────────────────────────────────────────────────────────────────────────────
# GB/T 7714 参考文献表 (43 条, 键名 = 英文 main.bbl 键名)
# 前 24 条与 main_CJTER.tex 现有条目保持一致
# ─────────────────────────────────────────────────────────────────────────────
BIB = [
 ("bade2010tka",
  "Bade MJ, Kohrt WM, Stevens-Lapsley JE. Outcomes before and after total knee arthroplasty compared to healthy adults. \\textit{J Orthop Sports Phys Ther}. 2010;40(9):559-567. doi:10.2519/jospt.2010.3317"),
 ("bland1986ba",
  "Bland JM, Altman DG. Statistical methods for assessing agreement between two methods of clinical measurement. \\textit{Lancet}. 1986;327(8476):307-310. doi:10.1016/S0140-6736(86)90837-8"),
 ("bland1999agreement",
  "Bland JM, Altman DG. Measuring agreement in method comparison studies. \\textit{Stat Methods Med Res}. 1999;8(2):135-160. doi:10.1177/096228029900800204"),
 ("buchanan2004estimation",
  "Buchanan TS, Lloyd DG, Manal K, et al. Neuromusculoskeletal modeling: estimation of muscle forces and joint moments and movements from measurements of neural command. \\textit{J Appl Biomech}. 2004;20(4):367-395. doi:10.1123/jab.20.4.367"),
 ("camargo2021comprehensive",
  "Camargo J, Ramanathan A, Flanagan W, et al. A comprehensive, open-source dataset of lower limb biomechanics in multiple conditions of stairs, ramps, and level-ground ambulation and transitions. \\textit{J Biomech}. 2021;119:110320. doi:10.1016/j.jbiomech.2021.110320"),
 ("chen2020koaprevalence",
  "Chen H, Li S, Zheng X, et al. The prevalence of symptomatic knee osteoarthritis in relation to age, sex, area, region, and body mass index in China: a systematic review and meta-analysis. \\textit{Front Med}. 2020;7:304. doi:10.3389/fmed.2020.00304"),
 ("delp2007opensim",
  "Delp SL, Anderson FC, Arnold AS, et al. OpenSim: open-source software to create and analyze dynamic simulations of movement. \\textit{IEEE Trans Biomed Eng}. 2007;54(11):1940-1950. doi:10.1109/TBME.2007.901024"),
 ("deurenberg1991bf",
  "Deurenberg P, Weststrate JA, Seidell JC. Body mass index as a measure of body fatness: age- and sex-specific prediction formulas. \\textit{Br J Nutr}. 1991;65(2):105-114. doi:10.1079/bjn19910073"),
 ("drouin2004reliability",
  "Drouin JM, Valovich-mcLeod TC, Shultz SJ, et al. Reliability and validity of the Biodex system 3 pro isokinetic dynamometer velocity, torque and position measurements. \\textit{Eur J Appl Physiol}. 2004;91(1):22-29. doi:10.1007/s00421-003-0933-0"),
 ("dvir2004isokinetics",
  "Dvir Z. Isokinetics: Muscle Testing, Interpretation and Clinical Applications. 2nd ed. Edinburgh: Churchill Livingstone; 2004."),
 ("erskine2009specific",
  "Erskine RM, Jones DA, Maganaris CN, et al. In vivo specific tension of the human quadriceps femoris muscle. \\textit{Eur J Appl Physiol}. 2009;106(6):827-838. doi:10.1007/s00421-009-1085-7"),
 ("gilon2026opencapmonocular",
  "Gilon S, Miller EY, Uhlrich SD. OpenCap monocular: 3D human kinematics and musculoskeletal dynamics from a single smartphone video. \\textit{arXiv preprint}. 2026. arXiv:2603.24733."),
 ("grindem2016rts",
  "Grindem H, Snyder-Mackler L, Moksnes H, et al. Simple decision rules can reduce reinjury risk by 84\\% after ACL reconstruction: the Delaware-Oslo ACL cohort study. \\textit{Br J Sports Med}. 2016;50(13):804-808. doi:10.1136/bjsports-2016-096031"),
 ("kanko2021concurrent",
  "Kanko RM, Laende EK, Davis EM, et al. Concurrent assessment of gait kinematics using markerless and marker-based motion capture. \\textit{J Biomech}. 2021;127:110665. doi:10.1016/j.jbiomech.2021.110665"),
 ("koo2016icc",
  "Koo TK, Li MY. A guideline of selecting and reporting intraclass correlation coefficients for reliability research. \\textit{J Chiropr Med}. 2016;15(2):155-163. doi:10.1016/j.jcm.2016.02.012"),
 ("kurtz2007projections",
  "Kurtz S, Ong K, Lau E, et al. Projections of primary and revision hip and knee arthroplasty in the United States from 2005 to 2030. \\textit{J Bone Joint Surg Am}. 2007;89(4):780-785. doi:10.2106/JBJS.F.00222"),
 ("liao2023epidemiology",
  "Liao W, Gao S, Liu Y, et al. Changes in epidemiological characteristics of knee arthroplasty in eastern, northern and central China between 2011 and 2020. \\textit{J Orthop Surg Res}. 2023;18:173. doi:10.1186/s13018-023-03600-3"),
 ("liu2025normative",
  "Liu K, Yin L, Zhang Y, et al. Normative isokinetic knee strength values and prediction models in non-athletic Chinese adults. \\textit{Front Bioeng Biotechnol}. 2025;13:1573267. doi:10.3389/fbioe.2025.1573267"),
 ("lloyd2003emg",
  "Lloyd DG, Besier TF. An EMG-driven musculoskeletal model to estimate muscle forces and knee joint moments in vivo. \\textit{J Biomech}. 2003;36(6):765-776. doi:10.1016/S0021-9290(03)00010-1"),
 ("loeza2023hq",
  "Loeza Maga\\~na P, Valdez Solis IG, Fern\\'andez Carapia DD, et al. Hamstrings/quadriceps ratio in isokinetic tests: are we looking in the wrong direction? \\textit{Apunts Sports Med}. 2023;58(218):100410. doi:10.1016/j.apunsm.2023.100410"),
 ("ludescher2011thigh",
  "Ludescher B, Rommel M, Willmer T, et al. Subcutaneous adipose tissue thickness in adults: correlation with BMI and recommendations for pen needle lengths for subcutaneous self-injection. \\textit{Clin Endocrinol}. 2011;75(6):786-790. doi:10.1111/j.1365-2265.2011.04132.x"),
 ("magruder2026chairrise",
  "Magruder RD, Hall M, Vainberg Y, et al. Smartphone video-based knee extension moments during chair rise relate to MRI measures of muscle force-generating capacity. \\textit{IEEE Trans Neural Syst Rehabil Eng}. 2026."),
 ("mizner2005quadriceps",
  "Mizner RL, Petterson SC, Snyder-Mackler L. Quadriceps strength and the time course of functional recovery after total knee arthroplasty. \\textit{J Orthop Sports Phys Ther}. 2005;35(7):424-436. doi:10.2519/jospt.2005.35.7.424"),
 ("moissenet2014three",
  "Moissenet F, Ch\\`eze L, Dumas R. A 3D lower limb musculoskeletal model for simultaneous estimation of musculo-tendon, joint contact, ligament and bone forces. \\textit{J Biomech}. 2014;47(1):50-58. doi:10.1016/j.jbiomech.2013.10.015"),
 ("moon2016tka",
  "Moon YW, Kim HJ, Ahn HS, et al. Serial changes of quadriceps and hamstring muscle strength following total knee arthroplasty: a meta-analysis. \\textit{PLoS One}. 2016;11(2):e0148193. doi:10.1371/journal.pone.0148193"),
 ("mundt2020estimation",
  "Mundt M, Koeppe A, David S, et al. Estimation of gait mechanics based on simulated and measured IMU data using an artificial neural network. \\textit{Front Bioeng Biotechnol}. 2020;8:41. doi:10.3389/fbioe.2020.00041"),
 ("narici1992pcsa",
  "Narici MV, Landoni L, Minetti AE. Assessment of human knee extensor muscles stress from in vivo physiological cross-sectional area and strength measurements. \\textit{Eur J Appl Physiol Occup Physiol}. 1992;65(5):438-444. doi:10.1007/BF00243511"),
 ("navandar2020aclbarriers",
  "Navandar A, Veiga S, Torres G, et al. The influence, barriers to and facilitators of anterior cruciate ligament rehabilitation adherence and participation: a scoping review. \\textit{Sports Med Open}. 2020;6:29. doi:10.1186/s40798-020-00258-7"),
 ("palmieri-smith2008quadriceps",
  "Palmieri-Smith RM, Thomas AC, Wojtys EM. Maximizing quadriceps strength after ACL reconstruction. \\textit{Clin Sports Med}. 2008;27(3):405-424. doi:10.1016/j.csm.2008.02.001"),
 ("patoz2021grf",
  "Patoz A, Lussiana T, Breine B, et al. Both a single sacral marker and the whole-body center of mass accurately estimate peak vertical ground reaction force in running. \\textit{Gait Posture}. 2021;89:186-192. doi:10.1016/j.gaitpost.2021.07.013"),
 ("perry2010gait",
  "Perry J, Burnfield JM. Gait Analysis: Normal and Pathological Function. 2nd ed. Thorofare, NJ: SLACK Incorporated; 2010."),
 ("rajagopal2016fullbody",
  "Rajagopal A, Dembia CL, DeMers MS, et al. Full-body musculoskeletal model for muscle-driven simulation of human gait. \\textit{IEEE Trans Biomed Eng}. 2016;63(10):2068-2079. doi:10.1109/TBME.2016.2586891"),
 ("ryan2024ajrr",
  "Ryan SP, Stambough JB, Huddleston JI, et al. Highlights of the 2023 American Joint Replacement Registry annual report. \\textit{Arthroplast Today}. 2024;26:101325. doi:10.1016/j.artd.2024.101325"),
 ("sartori2012emg",
  "Sartori M, Reggiani M, Farina D, et al. EMG-driven forward-dynamic estimation of muscle force and joint moment about multiple degrees of freedom in the human lower extremity. \\textit{PLoS One}. 2012;7(12):e52618. doi:10.1371/journal.pone.0052618"),
 ("stenum2021twodim",
  "Stenum J, Rossi C, Roemmich RT. Two-dimensional video-based analysis of human gait using pose estimation. \\textit{PLoS Comput Biol}. 2021;17(4):e1008935. doi:10.1371/journal.pcbi.1008935"),
 ("chen2024aclsurvey",
  "Tang H, Xiao YF, Liu WJ, et al. Preferences in anterior cruciate ligament reconstruction: a survey among orthopedic surgeons in China. \\textit{Medicine (Baltimore)}. 2024;103(7):e36482. doi:10.1097/MD.0000000000036482"),
 ("thai2026smartphone",
  "Thai CA, Marrone JR, Tran LC, et al. Smartphone-based gait assessment captures functional recovery following total knee arthroplasty. \\textit{Sensors (Basel)}. 2026;26(2):432. doi:10.3390/s26020432"),
 ("uhlrich2023opencap",
  "Uhlrich SD, Falisse A, Kidzi\\'nski L, et al. OpenCap: human movement dynamics from smartphone videos. \\textit{PLoS Comput Biol}. 2023;19(10):e1011462. doi:10.1371/journal.pcbi.1011462"),
 ("li2022wechat",
  "Wang Q, Hunter S, Lee RL, et al. Mobile rehabilitation support versus usual care in patients after total hip or knee arthroplasty: study protocol for a randomized controlled trial. \\textit{Trials}. 2022;23:553. doi:10.1186/s13063-022-06269-x"),
 ("werling2023addbiomechanics",
  "Werling K, Bianco NA, Raitor M, et al. AddBiomechanics: automating model scaling, inverse kinematics, and inverse dynamics from human motion data through sequential optimization. \\textit{PLoS One}. 2023;18(11):e0295152. doi:10.1371/journal.pone.0295152"),
 ("winter2009biomechanics",
  "Winter DA. Biomechanics and Motor Control of Human Movement. 4th ed. Hoboken, NJ: John Wiley \\& Sons; 2009. doi:10.1002/9780470549148"),
 ("zajac1989muscle",
  "Zajac FE. Muscle and tendon: properties, models, scaling, and application to biomechanics and motor control. \\textit{Crit Rev Biomed Eng}. 1989;17(4):359-411."),
 ("zhao2023smartphone",
  "Zhao R, Cheng L, Zheng Q, et al. A smartphone application-based remote rehabilitation system for post-total knee arthroplasty rehabilitation: a randomized controlled trial. \\textit{J Arthroplasty}. 2024;39(3):575-581.e8. doi:10.1016/j.arth.2023.08.019"),
]
assert len(BIB) == 43, len(BIB)

# ─────────────────────────────────────────────────────────────────────────────
# 引用插入规则: (锚点原文, 替换为)  —— 全部为字面量替换, 不使用正则替换串
# ─────────────────────────────────────────────────────────────────────────────
C = lambda *k: "\\cite{" + ", ".join(k) + "}"

RULES = [
 # ── 引言 ──────────────────────────────────────────────────────────────
 ("348 万例（Ryan~2024；Kurtz~2007）", "348 万例" + C("ryan2024ajrr", "kurtz2007projections")),
 ("术后股四头肌无力是最持久且功能受限最严重的后遗症之一（Mizner~2005）。",
  "术后股四头肌无力是最持久且功能受限最严重的后遗症之一" + C("mizner2005quadriceps") + "。"),
 ("但术后 6~月时相对健康成人仍存在约 43\\% 的持续缺损（Bade~2010）。",
  "但术后 6~月时相对健康成人仍存在约 43\\% 的持续缺损" + C("bade2010tka") + "。"),
 ("是 TKA 和 ACLR 康复的核心目标（Palmieri-Smith~2008）。",
  "是 TKA 和 ACLR 康复的核心目标" + C("palmieri-smith2008quadriceps") + "。"),
 ("使其仅局限于专门的康复中心和研究实验室（Drouin~2004）。",
  "使其仅局限于专门的康复中心和研究实验室" + C("dvir2004isokinetics", "drouin2004reliability") + "。"),
 ("标记点系统和专业生物力学分析（Moissenet~2014）。",
  "标记点系统和专业生物力学分析" + C("moissenet2014three") + "。"),
 ("从运动学输入估算关节力矩（Zajac~1989；Rajagopal~2016）。",
  "从运动学输入估算关节力矩" + C("zajac1989muscle", "rajagopal2016fullbody") + "。"),
 ("大幅降低设备和专业门槛（Stenum~2021；Kanko~2021）。",
  "大幅降低设备和专业门槛" + C("stenum2021twodim", "kanko2021concurrent") + "。"),
 ("已有研究分别验证了运动学处理精度（Kanko~2021）、肌肉骨骼模型公式（Lloyd~2003）和基于机器学习的残差校正（Mundt~2020），",
  "已有研究分别验证了运动学处理精度" + C("kanko2021concurrent") + "、肌肉骨骼模型公式"
  + C("lloyd2003emg", "sartori2012emg") + "和基于机器学习的残差校正"
  + C("buchanan2004estimation", "mundt2020estimation") + "，"),
 ("通过利用 AddBiomechanics 的开放获取基准数据集的两个受试者（AB06和AB07）",
  "通过利用 AddBiomechanics 的开放获取基准数据集" + C("werling2023addbiomechanics") + "的两个受试者（AB06和AB07）"),

 # ── 2.1 数据集与预处理 ────────────────────────────────────────────────
 ("来自 AddBiomechanics 开源数据集（Werling~2023），",
  "来自 AddBiomechanics 开源数据集" + C("werling2023addbiomechanics") + "，"),
 ("及相应的 OpenSim 逆运动学（IK）和逆动力学（ID）输出（Delp~2007）。",
  "及相应的 OpenSim 逆运动学（IK）和逆动力学（ID）输出" + C("delp2007opensim") + "。"),
 ("阶梯攀爬等工况（Camargo~2021）。",
  "阶梯攀爬等工况" + C("camargo2021comprehensive") + "。"),

 # ── 2.2 管线 ──────────────────────────────────────────────────────────
 ("使用 Rajagopal 等人（2016）的肌肉结构参数和 Zajac（1989）的激活动力学参数化",
  "使用 Rajagopal 等人（2016）的肌肉结构参数和 Zajac（1989）的激活动力学参数化"),   # 占位, 见下方 COMBINED
 ("BMI至体脂率（Deurenberg~1991）、大腿皮下脂肪厚度（Ludescher~2011）和股四头肌特异张力（Erskine~2009）",
  "BMI至体脂率" + C("deurenberg1991bf") + "、大腿皮下脂肪厚度" + C("ludescher2011thigh")
  + "和股四头肌特异张力" + C("erskine2009specific")),
 ("遵循 Liu 等人（2025）描述的临床肌力评估框架。",
  "遵循 Liu 等人（2025）描述的临床肌力评估框架" + C("liu2025normative") + "。"),

 # ── 2.4 / 2.6 ────────────────────────────────────────────────────────
 ("与 Liu 等人（2025）的中国成人等速肌力常模数据库（n~=~2,208）进行比较。",
  "与 Liu 等人（2025）的中国成人等速肌力常模数据库（n~=~2,208）" + C("liu2025normative") + "进行比较。"),
 ("遵循 Koo~\\&~Li 2016 双向随机效应、单测量、绝对一致定义，",
  "遵循 Koo~\\&~Li 2016 双向随机效应、单测量、绝对一致定义" + C("koo2016icc") + "，"),
 ("Bland-Altman 分析计算平均偏倚和 95\\% 一致性界限（$\\pm$1.96~SD）。",
  "Bland-Altman 分析" + C("bland1986ba", "bland1999agreement") + "计算平均偏倚和 95\\% 一致性界限（$\\pm$1.96~SD）。"),

 # ── 2.9 体型敏感性分析 ────────────────────────────────────────────────
 ("覆盖中国健康成人男性第~5--95 百分位范围（Liu~2025）。",
  "覆盖中国健康成人男性第~5--95 百分位范围" + C("liu2025normative") + "。"),

 # ── 3.2 Tier 2 结果 ──────────────────────────────────────────────────
 ("GBM 校正相较于未校正物理模型基线（RMSE = 53.22~N·m）提供了 49.7\\% 的 RMSE 改善。",
  "我们将其解读为无 EMG 模型在幅值标定上的局限，而非 Hill-type 模型的一般性质：同类模型在实测 EMG 驱动下 $R^{2}$ 可达约~0.91、平均残差约~12~N$\\cdot$m"
  + C("lloyd2003emg") + "，比此处无激活力输入时观测到的误差小一个数量级。GBM 校正相较于未校正物理模型基线（RMSE = 53.22~N·m）提供了 49.7\\% 的 RMSE 改善。"),
 ("Bland-Altman 分析（帧级池化）得出均值偏倚 1.82~N·m",
  "Bland-Altman 分析" + C("bland1986ba") + "（帧级池化）得出均值偏倚 1.82~N·m"),

 # ── 3.3 Tier 3 ───────────────────────────────────────────────────────
 ("对应中国健康成人常模（n~=~2,208）的第 95.4 百分位（z~=~1.68）",
  "对应中国健康成人常模（n~=~2,208）" + C("liu2025normative") + "的第 95.4 百分位（z~=~1.68）"),
 ("需与估算最大力矩利用率（步行峰值膝伸展力矩占估算最大等速力矩 239.4~N·m 的比值，约 23.5\\%）相区分，后者符合平地步行作为次极量活动的预期。",
  "需与估算最大力矩利用率（步行峰值膝伸展力矩占估算最大等速力矩 239.4~N·m 的比值，约 23.5\\%）相区分，后者符合平地步行作为次极量活动的预期。"
  "估算的 H/Q 比为 0.37~$\\pm$~0.17，低于非运动员成人等速测试报告的约 0.50--0.53" + C("loeza2023hq")
  + "，这是预期的，因为平地步行对膝屈肌施加的是近阈值、次极量的负荷。"),

 # ── 3.6 消融 / 4.x 讨论 ──────────────────────────────────────────────
 ("证实幅值标定具有根本性受试者特异性。",
  "证实幅值标定具有根本性受试者特异性" + C("lloyd2003emg") + "。"),
 ("证实幅值缩放具有根本性的受试者特异性（Lloyd~2003）。",
  "证实幅值缩放具有根本性的受试者特异性" + C("lloyd2003emg") + "。"),
 ("是确定通用校正模型是否可行的关键（Sartori~2012）。",
  "是确定通用校正模型是否可行的关键" + C("sartori2012emg") + "。"),
 ("将 BiomechEngine 的 RMSE（26.78~N·m）与 Liu 等人（2025）在其常模队列中开发的纯数据驱动预测模型进行横向对比",
  "将 BiomechEngine 的 RMSE（26.78~N·m）与 Liu 等人（2025）" + C("liu2025normative") + "在其常模队列中开发的纯数据驱动预测模型进行横向对比"),
]


def main():
    t = io.open(SRC, encoding="utf-8", newline="").read()
    io.open(BAK, "w", encoding="utf-8", newline="").write(t)
    print("已备份 ->", os.path.basename(BAK))

    # 缺陷修复: 重复的 "trial 内trial 内"
    n_dup = t.count("trial 内trial 内")
    t = t.replace("trial 内trial 内", "trial 内")
    # 缺陷修复: 裸编号表引用
    n_bare = t.count("（表~1）")
    t = t.replace("（表~1）", "（表~\\ref{tab:validation_cn}）")
    print("修复重复文字 %d 处; 裸编号表引用 %d 处" % (n_dup, n_bare))

    applied, missed = 0, []
    for old, new in RULES:
        if old == new:          # 占位规则
            continue
        if old in t:
            t = t.replace(old, new, 1)
            applied += 1
        else:
            missed.append(old[:46])
    print("引用替换: 命中 %d / %d" % (applied, len([r for r in RULES if r[0] != r[1]])))
    if missed:
        print("  未命中:")
        for m in missed:
            print("    -", m)

    # ── 追加参考文献表 ──
    bib = ["", "% " + "=" * 76,
           "% 参考文献 (GB/T 7714 格式, 键名与英文稿 main.bbl 一致)",
           "% " + "=" * 76,
           "", "\\begin{thebibliography}{43}", ""]
    for k, v in BIB:
        bib.append("\\bibitem{%s} %s" % (k, v))
        bib.append("")
    bib.append("\\end{thebibliography}")
    bib.append("")

    marker = "\\end{document}"
    assert marker in t
    t = t.replace(marker, "\n".join(bib) + "\n" + marker)

    io.open(SRC, "w", encoding="utf-8", newline="").write(t)
    print("已写入", os.path.basename(SRC))

    # ── 验证 ──
    t2 = io.open(SRC, encoding="utf-8", newline="").read()
    cites = re.findall(r"\\cite[a-z]*\{([^}]*)\}", t2)
    keys = set()
    for c in cites:
        keys |= {x.strip() for x in c.split(",")}
    defined = {k for k, _ in BIB}
    print()
    print("\\cite 调用 %d 处; 唯一键 %d; bibitem %d" % (len(cites), len(keys), len(defined)))
    print("  引用未定义:", sorted(keys - defined) or "无")
    print("  定义未引用:", sorted(defined - keys) or "无")


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    main()
