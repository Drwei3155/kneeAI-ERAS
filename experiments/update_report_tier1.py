# -*- coding: utf-8 -*-
"""update_report_tier1.py — 报告补充 Figure 2 重设计记录"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\投稿前全面审校报告.md"
t = io.open(P, encoding="utf-8").read()

add = """

### 9.6 Figure 2（Tier 1）重设计（2026-11-08 晚）

原图两个问题：**(A)** 只画了 208 个 trial 中的一个、200 帧（96,107 帧的 0.2%），容易被审稿人视为挑样本；**(B)** 线性计数轴把分布压成一根针，±0.5° 阈值线离数据很远，看不出分布形态。

改为：

- **(A)** 全部 208 个 trial 按试次时长归一化到 0–100%，画中位数线与 5th–95th 百分位带——用全部数据说话，且能看出少量正偏（滤波在快速转折处的残差）。
- **(B)** 对数计数轴、±0.5° 范围；只保留零线与 RMSE/ICC 注释。原计划标注 95% LoA，但正文的 ±0.161° 是"逐 trial 平均"的 LoA，而直方图是全部帧合并分布（pooled SD 0.1545°，合并 LoA 约 ±0.30°）；两者并置会引出"为什么 95% 线在 ±0.16 而尾巴到 ±0.3"的质疑，故图上不画 LoA，LoA 留在正文。
- 数值全部仍从 `tier1_engine_208.json` / `tier1_ba_208.json` 读取，未硬编码；RMSE 0.082、ICC 1.000、99.4% within ±0.5° 均与正文一致。
- 图注已同步改写；正文一字未动（"over 99% below 0.5°" 仍成立）。
- 备份：`figures/fig1_tier1_kinematic.*.bak_before_tier1_opt`、`generate_fig1_tier1.py.bak_before_tier1_opt`。
"""

assert "Figure 2（Tier 1）重设计" not in t
io.open(P, "w", encoding="utf-8", newline="\n").write(t + add)
print("report updated")
