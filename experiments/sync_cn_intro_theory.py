#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync_cn_intro_theory.py — 中文引言同步理论链 + 重写研究问题段
================================================================================
与英文改动对应:
  * 段3 末尾追加理论链 (肌肉冗余 -> GRF/EMG 两条信息途径 -> 三种退路及其特征)
  * 段4 重写为"判定能否 + 机制上为何不能", 并新增贡献陈述
7 条新文献在此引用, 避免"定义未引用"。
"""
import io, os, sys

ZH = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"
P = os.path.join(ZH, "main_Chinese.tex")
t = io.open(P, encoding="utf-8", newline="").read()
ok = miss = 0

# ── 1. 段3 末尾追加理论链 ────────────────────────────────────────────────────
ANCHOR3 = "从原始运动学保真度到力矩波形精度再到临床可解释性——进行验证。"

THEORY = (
"\r\n\r\n"
"这一设计目标与一条力学约束相冲突，值得明确说明。仅凭运动学估算关节力矩是一个\\textbf{欠定问题}："
"单一矢状面力矩平衡方程无法唯一确定跨膝各肌的力\\cite{crowninshield1981physiologically, "
"erdemir2007model, degroote2016indeterminate}。求解它需要关节运动学之外的信息，而已确立的此类信息"
"有两种来源。其一是\\textbf{实测外部载荷}：逆动力学需要骨骼模型、运动学以及实测的地面反作用力与力矩；"
"当后者缺失时，即便是为此专门设计的运动学估计器，其误差仍相当于关节力矩量程的约 6--18\\%"
"\\cite{tanghe2019probabilistic}。其二是\\textbf{实测肌肉激活}：把由肌电导出的兴奋度加入静态优化，"
"可显著改善关节力矩的跟踪精度，因为激活测量提供了优化准则本身无法给出的信息"
"\\cite{sartori2014hybrid}。因此，EMG 驱动的 Hill-type 模型能够达到高精度"
"\\cite{lloyd2003emg, sartori2012emg}；而当两种来源都缺失时，模型只能退回到优化准则本身、"
"静态生理横截面积（PCSA）权重分配，或经验性载荷模板。每种退路都有已知的特征：仅用优化的解对受试者"
"与 trial 相对不敏感，且幅值误差具有任务依赖性——在周期性平地步行中尚可接受，而在非周期或高负荷任务中"
"明显变差\\cite{imaninejad2020capacity, kim2009assessment}；解剖学权重无法区分腓肠肌与腘绳肌各自的"
"屈膝贡献；固定载荷模板不携带 trial 特异性的时序信息。因此，无 EMG、无测力台管线的误差，主要不是"
"可以被“修正掉”的工程缺陷，而是\\textbf{信息缺失的必然结果}。近期的无标记系统之所以能达到可用精度，"
"是通过基于物理的仿真与实验室训练的先验\\textbf{补上}了这些信息，而不是消除了对信息的需求"
"\\cite{uhlrich2023opencap, gilon2026opencapmonocular}。尚未明确的是：对于一种有意省略这两种来源的"
"形式化，其边界落在哪里，以及一个学习式校正对此能做什么、不能做什么。"
)

if ANCHOR3 in t:
    if "欠定问题" not in t:
        t = t.replace(ANCHOR3, ANCHOR3 + THEORY, 1); ok += 1
        print("  [OK] 段3 追加理论链")
    else:
        print("  [跳过] 理论链已存在")
else:
    miss += 1; print("  [未命中] 段3 末句锚点")

# ── 2. 重写段4 ───────────────────────────────────────────────────────────────
i = t.find("本研究通过系统性的三层次验证填补了这一空白")
j = t.find("\\section{材料与方法}")
if i < 0 or j < 0:
    miss += 1; print("  [未命中] 段4 边界")
else:
    while j > i and t[j - 1] in "\r\n":
        j -= 1
    NEW4 = (
"本研究以三层次评估回答这一问题，评估对象是 BiomechEngine 管线——一个仅从运动学输入估算膝关节力矩的"
"轻量级 Hill-type 框架，并为每一项结果配上对其底层局限的机制解释。我们检验三项假设："
"(1)~运动学处理保持输入关节角保真度；(2)~学习式残差校正可恢复估计力矩与逆动力学力矩波形之间的一致性；"
"(3)~该校正可不经重训迁移至第二位受试者。第四项一致性层面的分析把衍生的肌力指数与中国成人常模数据库对照。"
"这些假设以能力主张的形式陈述，因为此类管线通常正是这样被评估的；但本研究的贡献不在于确认其中任何一项，"
"而在于对第二、第三项为何失败给出机制性解释，以及由此得到的定量边界。利用 AddBiomechanics 的开放获取"
"基准数据集\\cite{werling2023addbiomechanics}，以受试者 AB06 为主要评估对象、AB07 为跨受试者评估对象，"
"我们证明：学习到的校正塌缩为对物理模型输出的单一受试者特异性缩放；该塌缩既解释了表观的精度提升，"
"也解释了迁移失败；而由此产生的最小可检测变化超过了该工具本想跟踪的肌力缺损幅度。这些发现界定了"
"仅用运动学的形式化能够支撑什么，并指明\\textbf{受试者特异的载荷标定}——而非更复杂的校正模型——"
"才是临床落地的前提。"
    )
    t = t[:i] + NEW4 + t[j:]
    ok += 1
    print("  [OK] 段4 已重写")

io.open(P, "w", encoding="utf-8", newline="").write(t)

# 验证
t2 = io.open(P, encoding="utf-8", newline="").read()
intro = t2[t2.find("\\section{引言}"):t2.find("\\section{材料与方法}")]
NEWKEYS = ["crowninshield1981physiologically", "erdemir2007model", "degroote2016indeterminate",
           "sartori2014hybrid", "tanghe2019probabilistic", "imaninejad2020capacity",
           "kim2009assessment"]
print("\n引言中 7 条新文献的引用检查:")
for k in NEWKEYS:
    print("  %-34s %s" % (k, "已引用" if k in intro else "**未引用**"))
print("\n引言字数: %d 字" % len(re.findall(r"[\u4e00-\u9fff]", intro)))
print("命中 %d, 未命中 %d" % (ok, miss))
sys.exit(1 if miss else 0)
