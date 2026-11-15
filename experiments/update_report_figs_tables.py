# -*- coding: utf-8 -*-
"""update_report_figs_tables.py — 报告：图表复核（第 10 节）"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\投稿前全面审校报告.md"
t = io.open(P, encoding="utf-8").read()
t = t.replace("（34 页，正文 11,732 词，摘要 344 词）", "（34 页，正文 11,812 词，摘要 344 词）")
t = t.replace("正文 11,732/12,000", "正文 11,812/12,000")

add = """

---

## 10. 其余图表复核（2026-11-08 晚）

五张表 + 九张图逐项核对，发现并修正的问题如下。

### 10.1 已修正

| # | 位置 | 问题 | 修正 |
|---|---|---|---|
| 1 | Table 2 图注/行 | Tier 2 的 RMSE 是"逐 trial 均值"，但图注只写 "RMSE"，而 Table 4/5 用的是 pooled RMSE（24.53 vs 26.78），读者会以为同一量对不上 | 图注加一句"Tier 2 行 RMSE 为逐 trial 均值 ± SD；pooled frame-level RMSE 为 24.53（校正）/51.57（未校正）"；补上未校正行的 ±15.53 |
| 2 | Fig 3 图注 | "Peak amplitude is underestimated by 26.4%" 紧接面板描述，易被误读为面板 A 也低估（面板 A 蓝色反而高于参考）；"peaks where the reference is near its minimum" 与面板 B 不符（0.65 s 处参考约 40 N·m，不是最低点） | 改为 "Across the 97 trials..."；"peaks at a phase where the reference is low and falling"；并注明 (A)/(B) 按逐 trial RMSE 最低/最高选取 |
| 3 | Fig 4 图注 + 图内注释 | pooled 散点图里写 "RMSE = 26.78 ± 7.38"（未说明是逐 trial 均值） | 图注改 "per-trial mean RMSE...（pooled 24.53）"；图内 box 改 "per-trial RMSE" |
| 4 | Fig 5（分布图）图注 | 面板 D 标注 "1.82 N·m (pooled)"，但图注只列 RMSE/ICC/r 的均值，未解释 pooled 偏置与逐 trial 偏置（3.81 ± 15.72）不同 | 图注补 signed per-trial bias = 3.81 ± 15.72，并说明 (D) 的 1.82 是 pooled frame-level 偏置 |
| 5 | Fig 6（Tier 3）图注 | 写 "grey histogram with fitted normal curve"，但面板 A 实际是平滑正态曲线 + 中央 80% 阴影 + 灰色尾部，没有直方图 | 改为 "normal curve fitted to the reported mean and SD, with the central 80% (P10–P90) shaded and the tails (<P10, >P90) in grey" |
| 6 | Fig 7（Tier 3）图内脚注 | 仍写 "internal-consistency and face-validity check" 与 "population mean (2.39)"，与正文口径不一致 | 改为 "internal-consistency check" 与 "male 20–40-year mean (2.39 N·m/kg)"（重新生成图） |
| 7 | Fig 8（跨 trial）图注 | 面板 A（r=-0.225, ICC=-0.094, bias=3.8）未给数值，只给了 B/C | 图注补上 A 的数值 |
| 8 | Table 5 图注 | AB06+GBM 的 OLS slope 0.135 与 Table 4 的 0.146 不同，未说明 | 加注：表 5 是 engine 输出，Table 4 是单独拟合的同特征模型，小的波形指标差异（0.135 vs 0.146）属预期 |

### 10.2 核对后确认无误（不改）

- **Table 4 "49,002 frames after exclusion of frames with zero reference moment"**：缓存里 49,196 帧、其中 194 帧参考值为 0，剔除后正好 49,002，图注准确。
- **Table 1 合计**：97+95+120+87+97+94+100 = 690；帧数合计 367,998，逐项相加一致。
- **Table 3**：逐 trial RMSE、pooled RMSE、峰值、ICC、r 与 JSON 一致；"Values are means over trials unless stated" 已把两种口径分开。
- **Fig 1 管线图**：Tier 1 "RMSE < 0.3°"（实际 0.082/0.123/0.161，均 <0.3）、Tier 2 26.78/0.144/49.7%、Tier 3 95.4th 与正文一致；未改。
- **Fig 8（七例）**：柱值与表 S10 逐项一致，7/7、6/7、51.7% 与图注一致。
- **Fig 9（B–A）**：bias +1.82、LoA [−46.1, +49.8] 与图注/正文一致。
- **Fig 2（Tier 1）**：已完成重设计（见 9.6 节）。

### 10.3 保留的观察（不影响投稿，供你知悉）

1. **Fig 7 面板 B 的复合指数分布呈双峰**，拟合正态只能近似；正文的 P95.4 与 ±1.5 SD 敏感性分析已覆盖锚点不确定性，故未改图。
2. **图页留白**：图环境为 `[h!]`，每张整页图下方留白，属投稿 PDF 常见现象，Frontiers 排版会重排。
3. **Fig 1 Tier 1 标注 "RMSE < 0.3°"**：是结果的概括（三个关节最大 0.161），不是 Methods 的 `<2°` 判据；不会混淆，未改。

### 10.4 本轮改动后的状态

正文 11,812 / 12,000 词，摘要 344 / 350，34 页；14 项核验全过；图注交叉核验与编译新鲜度全过。
"""

assert "其余图表复核" not in t
io.open(P, "w", encoding="utf-8", newline="\n").write(t + add)
print("report updated")
