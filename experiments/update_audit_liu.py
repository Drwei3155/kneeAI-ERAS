# -*- coding: utf-8 -*-
"""update_audit_liu.py — 审校报告：2.39 锚点已核实"""
import io
import re

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\投稿前全面审校报告.md"
t = io.open(P, encoding="utf-8").read()

old_start = "### 1.3 仍需你确认的一项"
i = t.find(old_start)
assert i > 0
# 替换从 1.3 标题到下一个 "---" 之间的整段
j = t.find("\n---", i)
assert j > 0

new = """### 1.3 已核实：Liu 2025 的 2.39 N·m/kg 锚点

2026-11-08 从 PMC 补充材料（Supplement 1，Table S1，60°/s）核到原始数值：

| 组 | n | EPT/BW (%) | 换算 (N·m/kg) |
|---|---:|---:|---:|
| 男性 20–29 | 323 | 250.61 ± 50.64 | 2.506 ± 0.506 |
| 男性 30–39 | 387 | 227.37 ± 45.72 | 2.274 ± 0.457 |

- **2.39 = 两组的等权平均**：(250.61 + 227.37)/2 = 238.99% = 2.390 N·m/kg。
- 样本加权平均为 **2.379 N·m/kg**（差 0.5%）；样本合并 SD ≈ 0.494，而引擎用的 0.482 正是两组 SD 的等权平均（48.18%）。
- 因此 2.39 不是凭空数，是"20–40 岁男性带"按两个十年组等权合并的结果；原稿写"population mean"略不精确。

**处理**：Methods 已改为"the mean of the 20–40-year male band (2.39 N·m/kg, the mean of the 20–29 and 30–39 groups at 60°/s, reported as 2.51 and 2.27 N·m/kg in that database)"。
P95.4 不变：±0.01 N·m/kg 对应约 ±0.02 个百分位，远小于文中 ±1.5 SD（P88.0–P98.6）的敏感性区间。
"""
t = t[:i] + new + t[j:]
io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("report updated")
