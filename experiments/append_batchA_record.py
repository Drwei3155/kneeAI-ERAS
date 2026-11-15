# -*- coding: utf-8 -*-
"""append_batchA_record.py — 审计报告追加 Batch A 执行记录"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\投稿前全稿审计_2026-11-14.md"
t = io.open(P, encoding="utf-8").read()

add = """

---

## 16. Batch A 执行记录（2026-11-15）

按 §13 P0 清单执行“零依赖”修复；未改动任何科学结论，未替换占位符（留待 Batch C）。

### 16.1 已完成

| 原问题 | 处理 | 验证 |
|---|---|---|
| C4 TIFF RGBA | 9 张 TIFF 全部白底展平为 **RGB**，300 dpi、尺寸不变 | PIL 复核 9/9 RGB |
| M1 13-trial 排除无敏感性 | 新增 `experiments/sensitivity_peak_filter.py` + `results/sensitivity_peak_filter.json`（110 trials：pooled 52.95/26.94，per-trial 53.72/27.52）；正文 Methods 2.1 加 1 句，S3 加段落 | 脚本可复跑；数字与独立审计一致 |
| M2 帧级 p 伪重复 | 正文删除帧级 p；Fig 4 图内 inset 与图注去掉 p；Statistical Analysis 加 autocorrelation/多重性说明 | PDF 检索无 frame-level p |
| M3 AB07 CI | 标注 “trial-level 95% CI” | PDF 已见 |
| C5 摘要口径 | 明确 oracle 恒定预测器；区分 24.53（engine）与 21.96/22.00（unclipped ablation）；摘要 355→345 词 | `pdf_wordcount.py` 345 |
| M5 GRF 口径 | 正文 9/14% → **8/13%**，与 S4 一致 | 正文/补充一致 |
| M6 版式 | 删除 `onehalfspacing`（单倍行距）；首页加 `Word count: 11,921; Figures: 9; Tables: 5; Language: British English` | 30 页、行号正常 |
| M8 报告规范 | Statistical Analysis 加 “STROBE / TRIPOD+AI” 声明句 | PDF 已见 |
| m1–m4 | 2°→“约 3%”；0.95→“slightly above 0.4–0.8”；11.5%→“mean of per-fold relative reductions”；S2 0.004→0.005 | 逐项 grep 通过 |
| m5 | Kanko/Moissenet 题名按出版原文；Gilon `{3D}` 防小写 | bbl 检索通过 |
| m9/m10 | 补充材料删除论文标题；加 “Tables S1–S3 accompany Sections S10–S12.” | 补充首页仅 “Supplementary Material” |
| m11/m12 | Fig 7 图注加“分布非正态，曲线仅示均值/SD”；Fig 2 图注 “acceptance threshold” → “descriptive reference band” | 图注/PDF 已见 |
| 补充材料排版 | S1 长路径 `\\texttt→\\path`、`\\emergencystretch`、宽表 `\\tabcolsep=3pt`；overfull hbox 9→0 | 补充 log 0 overfull、0 error |

### 16.2 当前状态（2026-11-15 22:50）

| 指标 | 修改前 | 修改后 |
|---|---:|---:|
| 主稿页数 | 34 | **30** |
| 摘要词数 | 344 | **345** |
| 正文词数 | 11,812 | **11,921**（余 79） |
| 补充材料 | 10 页 / 227 KB | 10 页 / 213 KB |
| 图 TIFF | 9×RGBA | **9×RGB, 300 dpi** |
| 参考文献题名 | 2 处措辞、1 处 3d | 已改 |
| 内部核验 | 47/47 | 47/47 仍全过 |
| 闸门 BLOCK | 18 | **18**（未变：C1/C5 占位符 + C7 git；含归档中文版的 8 项） |

### 16.3 评分变化（估计）

- 科学内容：52/70 → **62/70（~89%）**（设计 +2、统计 +4、一致性 +2、文献 +1、图表 +1；Bade/AB07 仍待核）
- 合规与行政：14/30 → **17/30（~57%）**（格式 +3；AI 声明、伦理、数据/代码仍缺）
- **总分：66 → 79/100（估计）**；完成 Batch B（AI/伦理/Bade/AB07）+ Batch C（仓库/DOI）后预计 **90–93**。

### 16.4 仍未完成（需你提供）

1. **Batch B**：AI 工具/版本/来源（写 Generative AI Statement）；IRB 名称/豁免号与知情同意基础；Bade 2010 的 80.0% 来源；AB07 性别/参数来源确认；Gilon 预印本是否已出版。
2. **Batch C**：GitHub 用户名/仓库 + Zenodo concept DOI；替换 main.tex L493 与 cover letter L114/116 占位符；重建 `v1.0-submission` tag；闸门 0 BLOCK。
3. **Batch D**：200 词 contribution statement + scope statement（cover letter 改造）。
4. 备注：正文只剩 79 词余量，Batch B 若再加内容需同步删等量（我可做 trim）。

### 16.5 备份

`main.tex.bak_before_auditfix_20261115`、`supplementary.tex.bak_before_auditfix_20261115`、`library.bib.bak_before_auditfix_20261115`、`generate_all_figures.py.bak_before_auditfix_20261115`（均在原目录）。
"""

assert "Batch A 执行记录" not in t
io.open(P, "w", encoding="utf-8", newline="\n").write(t + add)
print("audit report updated")
