# -*- coding: utf-8 -*-
"""update_audit_report_round2.py — 审校报告加入第二轮复核结果"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\投稿前全面审校报告.md"
t = io.open(P, encoding="utf-8").read()

# 更新页眉字数
t = t.replace("（34 页，正文 11,686 词，摘要 344 词）", "（34 页，正文 11,732 词，摘要 344 词）")
t = t.replace("正文 11,686/12,000", "正文 11,732/12,000")

add = """

---

## 8. 第二轮复核（2026-11-08 晚，独立重查）

第二轮换查法：文本级扫描 + 跨文档数字比对 + 图件视觉核对 + 成稿 PDF 线性重读。

### 8.1 自动扫描结果

| 项 | 结果 |
|---|---|
| 占位符/TODO/XXX | 0 |
| 重复句（≥60 字符） | 0 |
| 双空格 | 0 |
| 摘要数字是否都在正文 | 34 个数字，0 个缺失 |
| 图引用/标签 | 9 / 9 |
| 表引用/标签 | 10 / 5（每表多次引用，正常） |
| 补充材料编号 | S1–S13，3 表 |
| 跨文档关键数字（21.78/24.53/21.75/3.40/0.144/20.4/7.6/2.7/97/593/690/49,002/367,998） | 主稿/补充/cover letter 全部一致 |
| 旧数字残留（24.9/50.3/26.34/0.993/48.0%/fixed gain/load calibration） | 0 |

### 8.2 第二轮新发现并修正的 5 处

1. **Methods 语法**：经验系数列表里出现两个 "and"（"…factor (0.15), and the … factor (0.30), and the 0.5 factor…"）→ 删去第一个。
2. **Methods 旧框架残留**："The inclusion of hip and ankle context **allowed** the GBM to implicitly compensate for the absence of GRF… the GBM **acts** as a surrogate" —— 这断言 GBM 实际补偿了，与"校正只是重缩放"的结果冲突。改为 **was intended to let / was intended as**（设计意图）。
3. **Intro 断言收窄**："The error … is thus **not primarily an engineering shortfall** … but the expected consequence of missing information" —— 与"误差是固定传递的偏置"结果冲突。改为"expected to reflect the information that is missing, but which source dominates … has to be measured rather than assumed"。
4. **0.079 与 0.052 的真实差异**：核到 `ablation_linear_baseline.py` 的 L1 是在**训练帧**上拟合（0.079），而 3.9 的 α 是在**留出帧**上拟合（0.052）。原句把差异只归因于"低相关衰减"，不完整。改为"训练域 vs 留出域的分布偏移（S9）+ 留出域低相关衰减"。
5. **Cover letter**：仍写 "population-level screening" → 改为 "group-level screening"，与主稿统一。

### 8.3 图件视觉核对

- **Figure 8（七例）**：柱状图与表 S10 逐值一致；AB10 常数柱更高的"例外"清楚可见；caption 的 7/7、6/7、51.7% 均对得上。
- **Figure 3（力矩波形）**：黑=ID 参考、灰虚线=未校正、蓝=GBM，与 caption 一致。
- **Figure 4（散点）**：RMSE/r/n 与正文一致，OLS 线 y=0.091x+6.5 与 final_analysis 一致。
- ⚠️ **术语不一致（建议改，未改）**：Figure 3 图例与 Figure 4 横轴写作 **"Ground Truth"**，而正文反复强调"inverse dynamics reference, not an independently established ground truth"。若要彻底一致，把图例/轴标签改为 **"Inverse dynamics reference"** 并重新导出 300 dpi TIFF（改动 `generate_all_figures.py` 中两处字符串）。

### 8.4 第二轮结论

- 未发现新的数值错误；新发现集中在**措辞与旧框架残留**，已修 5 处。
- 唯一遗留的术语问题是图内 "Ground Truth" 标签（不影响数据，属一致性打磨）。
- 最终：正文 11,732 词、摘要 344 词、34 页；14 项核验全过；47 项数字核验全过；crosscheck 无新增不一致。
"""

assert "第二轮复核" not in t
io.open(P, "w", encoding="utf-8", newline="\n").write(t + add)
print("report updated")
