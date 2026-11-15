# -*- coding: utf-8 -*-
"""add_v4_notes.py — 在执行报告与评估文档中补记 v4 处理结果"""
import io

MF = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"

report = MF + r"\修订执行报告_v3.md"
add = """

---

## 补记：v4（2026-11-08）— P0-1 / P0-2 已处理

在保持全部数据不变的前提下，v4 稿改了三处表述：

1. **标定≈常数**（Results 3.9、S13、摘要、结论）：加入"仅尺度标定后输出 SD 3.40~N·m（参考 21.75），
   RMSE 21.78 与常数 21.75 无差异，R²<1%"，结论改为 **calibration is necessary but not sufficient**。
2. **增益口径**（Results 3.8、摘要）：明确 0.079 是低相关（r=0.085）下的衰减斜率、不是物理增益，
   直接拟合为 0.052；误差中 +32.9~N·m（41% MSE）为偏置。摘要由 "fixed gain" 改为 "fixed affine distortion"。
3. **P1**：标题收窄为 "A Single-Subject Substitution Experiment with Seven-Subject Replication"；
   消融表注标注常数为 oracle；MDC 段加 within-session 假设；摘要压到 344 词。

**验证**：5 份稿件编译 0 error / 0 undef；14 项核验全过；新增数字核验 47/47；
正文 11,651 词、摘要 344 词；crosscheck 无新增不一致。
"""
t = io.open(report, encoding="utf-8").read()
assert "补记：v4" not in t
io.open(report, "w", encoding="utf-8", newline="\n").write(t + add)
print("report updated")

appr = MF + r"\投稿意义与科学性评估_v3.md"
a = io.open(appr, encoding="utf-8").read()
banner = """
> **更新（2026-11-08）**：本评估列出的 P0-1（标定≈常数）与 P0-2（增益/偏置口径）已在 v4 稿中处理：
> 3.9 与 S13 明确写出标定后输出 SD 3.40、与常数 21.75 无差异、R²<1%，结论改为 "necessary but not sufficient"；
> 3.8 说明 0.079 是低相关下的衰减斜率（直接拟合 0.052），偏置占 41% MSE；标题收窄为单受试者替换 + 七例复现。
> 本文其余判断（贡献分级、P1 建议、期刊策略）仍适用。
"""
marker = "---\n\n## 0. 结论先行"
assert marker in a and "更新（2026-11-08）" not in a
a = a.replace(marker, banner + "\n" + marker, 1)
io.open(appr, "w", encoding="utf-8", newline="\n").write(a)
print("appraisal updated")
