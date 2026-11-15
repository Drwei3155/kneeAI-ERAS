#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync_cn_abstract.py — 把新标题与摘要同步到两份中文稿
================================================================================
英文新摘要: 347 词, 机制前置 (Frontiers 限 350)
中文稿摘要原本是长段式、以管线为主语; 现改为同样的机制前置结构, 并控制篇幅。
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ZH = os.path.join(E, "archive", "CJTER_Chinese")

NEW_ZH_ABS = r"""\noindent\textbf{背景：}全膝关节置换术（TKA）与前交叉韧带重建术（ACLR）术后的膝肌力评估，目前仍依赖多数临床机构不具备的实验室设备。仅凭运动学推算关节力矩在力学上是\textbf{欠定}问题：矢状面力矩平衡方程无法唯一确定跨膝各肌的力，而两条既有的补充信息途径——实测地面反作用力与实测肌肉激活——在该配置下均缺失。

\noindent\textbf{目的：}判定一条无 EMG 的 Hill-type 管线能否仅凭运动学输入估算膝力矩，并从机制上解释其为何不能。检验三项假设：(1)~运动学处理保持输入保真度；(2)~学习式残差校正可恢复与逆动力学的一致性；(3)~该校正可不经重训迁移至第二位受试者。

\noindent\textbf{方法：}参考数据取自 AddBiomechanics 的两位受试者：AB06（男性，74.8~kg，1.80~m）与 AB07（女性，55~kg，1.65~m）。Hill-type 模型在不使用 EMG 与测力台的条件下，从标记点导出的运动学估算膝力矩，并以梯度提升机（GBM）残差校正增强；该校正仅在 AB06 split2--4 上训练，在留出的 split0--1 上评估（97 个 trial）。迁移测试把 AB06 训练所得校正原样应用于 AB07（95 个 trial）。

\noindent\textbf{结果：}运动学处理保持输入保真度（膝 RMSE~=~0.082$^{\circ}$），物理模型提供了可测量的精度份额（移除其输出使 RMSE 改善损失 21.0\%）。但学习到的校正几乎未贡献额外价值：它退化为对物理模型输出的\textbf{单一全局缩放}，一个两参数线性模型即可匹配完整 15 特征非线性模型的留出 RMSE 至 0.2\% 以内（22.00 对 21.96~N$\cdot$m）。校正后 trial 内一致性仍然很差（ICC(2,1)~=~0.144；$r$~=~0.226），且校正只是把峰值力矩误差由 $+$87\% 反转为 $-$26.4\%。由于该缩放是受试者与会话的属性而非步态状态的函数，它无法迁移：原样应用于 AB07 时把池化 RMSE 由 30.91 降至 19.51~N$\cdot$m，却使 trial 内 ICC(2,1) 降至 $-$0.046 并使 $r$ 反号。因此池化 RMSE 在此不可靠——一个不含任何波形信息的常数预测器的池化 RMSE（21.75~N$\cdot$m）低于所有拟合模型。最小可检测变化为 20.4~N$\cdot$m。

\noindent\textbf{结论：}无 EMG 的 Hill-type 管线能保持运动学保真度，并从其物理主干中提取真实但有上限的价值，但既不能复现膝力矩波形，也不能复现其幅值。该失败是机制性的：学习到的校正是一个固定的、受试者特异的缩放，无法适应新个体。其最小可检测变化超过临床报告的 20--40\% 肌力缺损，故该配置至多支持人群层面的筛查；个体化监测需要受试者特异的载荷标定，而非更复杂的校正模型。"""

TITLE_ZH = ("轻量级无EMG膝关节力矩估计的适用边界：残差校正为何无法迁移的机制分析")

TARGETS = [
    (os.path.join(ZH, "main_Chinese.tex"), "plain"),
    (os.path.join(ZH, "main_CJTER.tex"), "cjter"),
]

for path, kind in TARGETS:
    t = io.open(path, encoding="utf-8", newline="").read()
    n = os.path.basename(path)
    changed = []

    # 1. 标题
    m = re.search(r"\\title\{(.*?)\}", t, re.S)
    if m:
        t = t[:m.start()] + "\\title{" + TITLE_ZH + "}" + t[m.end():]
        changed.append("标题")
    else:
        print("  [警告] %s 未找到 \\title" % n)

    # 2. 摘要: 替换整个 abstract 环境
    ai = t.find("\\begin{abstract}")
    aj = t.find("\\end{abstract}")
    if ai >= 0 and aj >= 0:
        old_abs = t[ai:aj]
        t = t[:ai] + "\\begin{abstract}\n\n" + NEW_ZH_ABS + "\n\n" + t[aj:]
        changed.append("摘要(%d->%d 字符)" % (len(old_abs), len(NEW_ZH_ABS)))
    else:
        print("  [警告] %s 未找到 abstract 环境" % n)

    io.open(path, "w", encoding="utf-8", newline="").write(t)
    print("%-20s 已更新: %s" % (n, ", ".join(changed)))
