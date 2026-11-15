# -*- coding: utf-8 -*-
"""
同步中文稿的噪声分析段到重写后的结果。

旧：31.46 ± 9.59 基线（独立脚本，含两个参数 bug + 漏传 hip/ankle 特征），
    并附一大段"批处理 vs 逐 trial 模式差异"的解释。
新：26.78 ± 7.38 基线（复用主分析 process_one_trial，σ=0 逐位复现），
    该解释已不成立，删除。
"""
import shutil
from pathlib import Path

BASE = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese")

# ---------------------------------------------------------------- 中文全稿
P1 = BASE / "main_Chinese.tex"
shutil.copy2(P1, P1.with_suffix(".tex.bak_before_noise_sync"))
t1 = P1.read_text(encoding="utf-8")
lines = t1.split("\n")
idx = next(i for i, ln in enumerate(lines) if "运动学输入质量是最终采用无标记姿态估计部署时的关键考量" in ln)

NEW1 = (
    "运动学输入质量是最终采用无标记姿态估计部署时的关键考量，因为其引入的关节角误差显著大于光学动捕"
    "（健康成人步行中报告的髋平均绝对误差 4.0$^{\\circ}$、膝 5.6$^{\\circ}$、踝 7.4$^{\\circ}$"
    "\\cite{stenum2021twodim}）。为量化这一敏感性，我们向全部 97 个评估 trial 的输入膝角时间序列添加受控"
    "高斯噪声（$\\sigma$~=~1$^{\\circ}$,~2$^{\\circ}$,~5$^{\\circ}$），并经由与主分析**完全相同的代码路径**"
    "重新运行带 GBM 校正的完整 BiomechEngine 管线；因此 $\\sigma$~=~0$^{\\circ}$ 的基线精确复现主结果"
    "（逐 trial 均值 26.78~$\\pm$~7.38~N$\\cdot$m，池化 24.53~N$\\cdot$m）。噪声仅加于膝角一列，其余各列"
    "逐字节保留；同一 trial 内各 $\\sigma$ 共用同一组单位噪声，故 $\\sigma$~=~1$^{\\circ}$ 的扰动包含于 "
    "$\\sigma$~=~5$^{\\circ}$。$\\sigma$~=~1$^{\\circ}$ 时 RMSE 升至 27.75~$\\pm$~7.08~N$\\cdot$m"
    "（+3.6\\%），$\\sigma$~=~2$^{\\circ}$ 时升至 30.29~$\\pm$~6.81~N$\\cdot$m（+13.1\\%），"
    "$\\sigma$~=~5$^{\\circ}$ 时升至 39.58~$\\pm$~7.56~N$\\cdot$m（+47.8\\%），仍低于未校正物理模型基线"
    "（53.22~N$\\cdot$m），但远高于同类模型在实测 EMG 驱动下的精度\\cite{buchanan2004estimation}。"
    "退化在本区间内是渐进而非灾难性的，与 Savitzky-Golay 滤波（窗口 11 帧，约 55~ms）抑制高频扰动一致，"
    "但并不轻微：$\\sigma$~=~5$^{\\circ}$ 时约恢复为主结果误差的一半。这些结果表明，管线能够容忍不超过 "
    "5$^{\\circ}$ 的附加膝角噪声——处于单相机无标记姿态估计所报告误差范围的下段"
    "\\cite{stenum2021twodim, kanko2021concurrent}——而不超过未校正物理模型基线，从而支持本研究使用的"
    "“无标记兼容”定位。本研究并未在真实无标记视频上验证该管线；这一步被有意推迟到后续临床研究。"
    "这些噪声注入仿真仍为视频来源运动学输入下的预期性能提供了一个定量下界。"
)
lines[idx] = NEW1
P1.write_text("\n".join(lines), encoding="utf-8")
print("[ OK ] main_Chinese.tex 噪声段已重写")

# ---------------------------------------------------------------- 中文短稿
P2 = BASE / "main_CJTER.tex"
shutil.copy2(P2, P2.with_suffix(".tex.bak_before_noise_sync"))
t2 = P2.read_text(encoding="utf-8")
lines2 = t2.split("\n")
idx2 = next(i for i, ln in enumerate(lines2) if "为评估管线对运动学输入质量的稳健性" in ln)

NEW2 = (
    "为评估管线对运动学输入质量的稳健性（对未来采用视频姿态估计至关重要，视频通常较光学动捕引入3--5°额外噪声"
    "\\cite{stenum2021}），本研究向全部97个评估trial的输入膝角度中添加可控高斯噪声"
    "（$\\sigma$~=~1°,~2°,~5°），并经与主分析**完全相同的代码路径**重新运行完整BiomechEngine管线，"
    "故$\\sigma$~=~0°基线精确复现主结果（26.78~$\\pm$~7.38~N·m）。$\\sigma$~=~1°时RMSE升至"
    "27.75~$\\pm$~7.08~N·m（+3.6\\%），$\\sigma$~=~2°时增至30.29~$\\pm$~6.81~N·m（+13.1\\%），"
    "$\\sigma$~=~5°时达39.58~$\\pm$~7.56~N·m（+47.8\\%），仍低于未校正物理模型基线（53.22~N·m），"
    "但远高于同类模型在实测EMG驱动下的精度\\cite{buchanan2004}。噪声仅加于膝角一列，结论不外推到"
    "髋、踝同时加噪的情形。"
)
lines2[idx2] = NEW2
P2.write_text("\n".join(lines2), encoding="utf-8")
print("[ OK ] main_CJTER.tex 噪声段已重写")
