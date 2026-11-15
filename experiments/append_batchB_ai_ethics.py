# -*- coding: utf-8 -*-
"""append_batchB_ai_ethics.py — 报告追加 AI/伦理完成记录"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\投稿前全稿审计_2026-11-14.md"
t = io.open(P, encoding="utf-8").read()

add = """

### 17.6 AI 声明与伦理声明（2026-11-15 23:10 已执行）

- **Generative AI Statement** 已写入（Data Availability 之前）：
  “The authors used DeepSeek-V4.1 (DeepSeek, accessed through the DeepSeek API) for English-language polishing of the manuscript text. No generative AI was used to generate, analyse, or interpret the data, and all figures were generated programmatically from the analysed data. The authors reviewed and take full responsibility for the content of the manuscript.”
- **Acknowledgements** 已加一句 AI 披露（Frontiers 要求 Acknowledgements + Methods 双披露）。
- **Ethics Statement** 已改写为：公开去标识数据；原始研究取得伦理批准并在去标识后开放共享；本二次分析无招募、无干预、无可识别数据，按机构政策豁免伦理批准与额外知情同意。
- **待人工确认**：① 伦理委员会全名/豁免号（若有，补入）；② 原始 Camargo/AddBiomechanics 数据文档中的知情同意表述（若无，可保留现表述或改为“distributed as de-identified open data for research use”）；③ 若 AI 也用于绘图，需在声明中补列并说明工具/版本。
- 当前：30 页，摘要 345，正文 **11,951**（余 49），补充 10 页；47/47 核验全过；闸门 18 BLOCK（仅 C1/C5 占位符 + C7 git；含归档中文版 8 项）。
- 评分估计：科学 66/70、合规 20/30 → **约 86/100**；完成 Batch C 后预计 92–95。
"""

assert "AI 声明与伦理声明" not in t
io.open(P, "w", encoding="utf-8", newline="\n").write(t + add)
print("report updated")
