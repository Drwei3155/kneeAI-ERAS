# -*- coding: utf-8 -*-
"""append_figure_audit.py — 报告追加图片审查与 AI/伦理定稿记录"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\投稿前全稿审计_2026-11-14.md"
t = io.open(P, encoding="utf-8").read()

add = """

### 17.7 图片审查（AI 绘图披露依据，2026-11-15 23:25）

逐一检查 9 张图的文件元数据与生成脚本：

| 图 | 文件 | 生成脚本 | 元数据 | 结论 |
|---|---|---|---|---|
| Fig 1 | fig1_pipeline | figures/generate_fig1_pipeline.py | PNG Software=Matplotlib 3.7.5；PDF Creator/Producer=Matplotlib | Python 程序化示意图 |
| Fig 2 | fig1_tier1_kinematic | figures/generate_fig1_tier1.py | 同上 | Python |
| Fig 3 | fig2_torque_timeseries | generate_all_figures.py | 同上 | Python |
| Fig 4 | fig3_scatter | generate_all_figures.py | 同上 | Python |
| Fig 5 | fig4_bland_altman | generate_all_figures.py | 同上 | Python |
| Fig 6 | fig5_distributions | generate_all_figures.py | 同上 | Python |
| Fig 7 | fig6_tier3_normative | figures/generate_fig6_tier3.py | 同上 | Python |
| Fig 8 | fig8_seven_subject_summary | make_fig7_seven_subjects.py | 同上 | Python |
| Fig 9 | fig7_cross_trial | figures/export_fig7_vector.py | 同上 | Python |

- 所有 PNG 的 `Software` 字段与 PDF 的 `Creator/Producer` 均为 **Matplotlib v3.7.5**；9 张图均 300 dpi、RGB TIFF。
- **结论**：图为**数据驱动的 Python/Matplotlib 程序化渲染**，没有生成式图像模型（DALL·E/Midjourney 等）参与；AI 仅可能辅助编写绘图代码。据此把 AI 声明写成“语言润色 + 绘图代码辅助”，比“AI 绘图”准确，也符合 Frontiers 的披露要求。

### 17.8 AI/伦理定稿（2026-11-15 23:28）

- **Generative AI Statement** 更新为：
  “The authors used DeepSeek-V4.1 (DeepSeek, accessed through the DeepSeek API) for English-language polishing of the manuscript text and for assistance in preparing the Python/Matplotlib plotting code. All figures were rendered programmatically with Python (Matplotlib v3.7.5) from the analysed data; no generative image model was used to create or edit any figure, and no generative AI was used to generate, analyse, or interpret the scientific data. The authors reviewed and take full responsibility for the content of the manuscript.”
- Acknowledgements 同步披露。
- **Ethics Statement** 按“无豁免号”改写：数据为公开去标识数据；二次分析无招募/干预/可识别数据；按佛山市三水区人民医院政策豁免伦理批准与额外知情同意；**无单独批准号**（“no separate approval number was required for this exempt secondary analysis”）。删除了原先“原始研究已获伦理批准/同意”的未核实表述，改为“distributed for open research use in de-identified form”。
- 当前：30 页；摘要 345；正文 **11,957**（余 43）；补充 10 页；47/47 核验全过；闸门 18 BLOCK（仅 C1/C5 占位符 + C7 git + 归档中文版）。
- 评分估计：科学 66/70、合规 21/30 → **约 87/100**。
- 仍需你：GitHub 用户名 + Zenodo（Batch C）；伦理委员会名称/豁免号如后续能拿到，可补一句（非必须）。
"""

assert "图片审查（AI 绘图披露依据" not in t
io.open(P, "w", encoding="utf-8", newline="\n").write(t + add)
print("report updated")
