# -*- coding: utf-8 -*-
"""update_audit_report_figures.py — 报告加入图件重绘与逐张复检"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\投稿前全面审校报告.md"
t = io.open(P, encoding="utf-8").read()

add = """

---

## 9. 图件重绘与逐张复检（2026-11-08 晚）

### 9.1 改了什么

| 图 | 位置 | 原标签 | 现标签 |
|---|---|---|---|
| Figure 3（力矩波形） | 两面板图例 | `Ground Truth (Inverse Dynamics)` | `Inverse Dynamics Reference` |
| Figure 4（散点） | 横轴 | `Ground Truth Knee Moment (N·m)` | `Inverse Dynamics Knee Moment (N·m)` |
| Figure 5（B–A） | 纵轴 | `Difference (Est − GT, N·m)` | `Difference (Est − Ref, N·m)` |

改的是 `generate_all_figures.py` 中三处字符串，数据、坐标范围、配色、字号均未动。改前已备份原脚本与图2–5的 png/tiff/pdf（`*.bak_before_labelfix`）。

### 9.2 重绘范围

运行脚本后重绘了 7 张：`fig1_pipeline`、`fig1_tier1_kinematic`、`fig2_torque_timeseries`、`fig3_scatter`、`fig4_bland_altman`、`fig5_distributions`、`fig6_tier3_normative`。
`fig7_cross_trial` 与 `fig8_seven_subject_summary` 未重绘（它们的轴/图例原本就是 `Reference`，无 Ground Truth 标签）。

### 9.3 逐张复检结果（9/9）

| 显示编号 | 文件 | 核对内容 | 结果 |
|---|---|---|---|
| Figure 1 | fig1_pipeline | 四阶段、Tier 1/2/3 数值（0.082/1.000、26.78/0.144/49.7%、95.4th）与正文一致 | ✅ |
| Figure 2 | fig1_tier1_kinematic | 99.4% within ±0.5°、RMSE 0.082、ICC 1.00 与正文/图注一致 | ✅ |
| Figure 3 | fig2_torque_timeseries | 黑/灰/蓝配色与图注一致；图例已改为 Inverse Dynamics Reference；峰值低估 26.4% 与正文一致 | ✅ |
| Figure 4 | fig3_scatter | RMSE 26.78、r 0.226、n 49,002、97 trials、OLS y=0.091x+6.5 与正文一致；横轴已改 | ✅ |
| Figure 5 | fig4_bland_altman | bias +1.82、95% LoA [−46.1, 49.8] 与图注一致；纵轴 Est − Ref 已改 | ✅ |
| Figure 6 | fig5_distributions | 26.78±7.38、0.144±0.151、0.226±0.208、pooled bias 1.82 与图注一致 | ✅ |
| Figure 7 | fig6_tier3_normative | 2.39 均值、P95 3.20、n=710 子组、42.2±6.7 与正文一致；脚注"internal-consistency and face-validity"与正文口径一致 | ✅ |
| Figure 8 | fig8_seven_subject_summary | 七例柱值与表 S10 逐项一致；AB10 例外可见；7/7、6/7、51.7% 与图注一致 | ✅ |
| Figure 9 | fig7_cross_trial | 三面板 r/ICC/bias（−0.225/0.383/0.344；−0.094/0.304/0.247）与图注一致；轴为 Reference | ✅ |

### 9.4 编译产物核对

- `pdftotext` 检索：`Inverse Dynamics Reference` ×2、`Inverse Dynamics Knee Moment` ×1、`Difference (Est` ×1、**`Ground Truth` ×0**。
- 渲染主稿第 29、30 页目检：Figure 3 图例、Figure 4 横轴均已更新，字体/线型/数值无变化。
- 9 张 TIFF 全部 300 dpi，像素尺寸与改前一致（2218×1047 至 3567×1046）。
- 主稿重编译：34 页、0 error、0 undefined ref；正文 11,732 词、摘要 344 词。
- 14 项核验全过；图注交叉核验 8 项 / 44 值无变化。

### 9.5 一点版式观察（不影响投稿）

图 3/4 等整页图下方留白较多，因为图环境用 `[h!]`、每张图约半页，LaTeX 不愿把两张堆在一页。这是投稿 PDF 的常见现象，Frontiers 排版环节会重排；若想现在压缩页数，可把 `[h!]` 改为 `[p]`（浮动页），但会改动分页，收益不大，故未改。
"""

assert "图件重绘与逐张复检" not in t
io.open(P, "w", encoding="utf-8", newline="\n").write(t + add)
print("report updated")
