# -*- coding: utf-8 -*-
"""生成本轮（数字核验与实质修正）的修订台账。"""
import datetime
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
STAMP = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

DOC = f"""# 修订台账：第 3 轮 — 全量数字核验与实质修正

生成时间：{STAMP}

本轮性质与前两轮不同：不是扩展证据，而是**对已有数字做穷尽核验**，并修正了三处无法复现或口径错误的表述。

---

## 一、核验规模

对论文中 224 个项目、748 个数值做了逐项交叉核验：

| 类别 | 项数 | 数值数 | 一致 | 口径差异 | 无法核验 | 真错误 |
|---|---:|---:|---:|---:|---:|---:|
| 表格 | 91 | 493 | 89 | 0 | 0 | 4 |
| 图注 | 8 | 44 | 8 | 0 | 0 | 0 |
| 正文 | 125 | 211 | 109 | 7 | 7 | 3 |
| 合计 | 224 | 748 | 206 | 7 | 7 | **7** |

核验脚本：`experiments/crosscheck_data_figures.py`
报告：`experiments/results/data_figure_crosscheck_report.md`

---

## 二、5 类"无 JSON 佐证"数字的复核结果

此前论文中有 5 类数字在 results/ 下找不到原始输出，本轮全部重跑并落盘。

| # | 论文原值 | 复算值 | 判定 |
|---|---|---|---|
| 1 | 训练域 r=0.926, RMSE=18.52, 358 trials / 156,592 frames | r=**0.925472**, RMSE=**18.5203**, **358 / 156,592 完全吻合** | ✅ 一致 |
| 2 | 验证子集 r=0.922, RMSE=18.97 | r=**0.922387**, RMSE=**18.9698**（15,660 帧） | ✅ 一致 |
| 3 | "amplitude correlation fell by a factor of **4.1**" | 分子为训练域**残差** pooled r、分母为留出域**力矩**逐 trial r 均值 | ❌ **口径混搭** |
| 4a | 体质量 ±20 kg → **4.2 N·m (CV 8.3%)** | **8.06 N·m (CV 15.55%)** | ❌ 无法复现 |
| 4b | 身高 ±0.15 m → **1.8 N·m (CV 3.6%)** | **2.96 N·m (CV 5.80%)** | ❌ 无法复现 |
| 5a | 13 运动学特征"合计贡献 **22.85 N·m**" | 联合置换 **15.64 ± 0.14**；算术和 **21.73** | ❌ 两者都不是 |
| 5b | 物理模型约为全部运动学特征的 **1.6 倍** | 对联合置换 **2.36**；对算术和 **1.70** | ❌ 不成立 |

新增佐证文件（均在 `experiments/results/`）：
- `training_domain_metrics.json`（第 1、2 项）
- `ablation_kinematic_joint.json`（第 5 项，含 22.85 的 10 种候选定义与判定）
- `anthropometric_sensitivity.json`（第 4 项，9×8 全网格 + 6 种 CV 定义）
- `anthropometric_sensitivity_with_gbm.json`（含 GBM 校正对照）
- `numerical_verification_report.md`（完整中文报告）

重训模型写入 `experiments/results/_tmp_retrain/`，**主模型 `gbm_correction_heldout.pkl` 的 SHA256 未变**。

---

## 三、三处实质修正

### 修正 1：22.85 N·m → 15.64 N·m（联合置换），1.6 倍 → 2.4 倍

**原文**：
> …and the 13 kinematic descriptors combined contributed 22.85~N·m. The physical model's estimated moment was thus roughly 1.6 times as influential as all kinematic descriptors together and 7.2 times as influential as the strongest single descriptor.

**问题**：22.85 无法用任何定义复现。逐特征重要性**逐位复现**了旧 JSON（M_net = −36.9091±0.3212、ankle = −5.1514，偏差 0.000000），算术和为 21.7336；联合置换为 15.6422±0.1365。最可能是早期运行留下的陈旧值（`ablation_linear_baseline.py` 文档字符串记有 M_net=37.92、和=22.85，而当前运行是 36.91、21.73）。

**改后**：
> …and permuting all 13 kinematic descriptors jointly increased RMSE by 15.64 $\\pm$ 0.14~N$\\cdot$m, less than the sum of their individual contributions because they are mutually correlated. The physical model's estimated moment was thus roughly 2.4 times as influential as all kinematic descriptors together and 7.2 times as influential as the strongest single descriptor.

**方法学依据**：13 个特征高度相关，逐特征相加会重复计算共享方差；联合置换才是"合计贡献"的正确度量。
**7.2 倍保持不变**——已验证 36.91 / 5.1514 = 7.165。

### 修正 2："4.1 倍" → 并列报告

**原文**：
> The amplitude correlation therefore fell by a factor of 4.1 outside the training domain…

**问题**：分子 0.926 是训练域**残差**的池化相关，分母 0.226 是留出域**力矩**的逐 trial 相关均值——两个不同的量，比值无意义。同口径下：逐 trial 力矩 0.729/0.226 = 3.22；池化力矩 0.773/0.136 = 5.69；残差 0.9255/0.8347 = 1.11。

**改后**：
> The amplitude correlation was therefore far lower outside the training domain (mean per-trial moment $r = 0.226$) than the residual correlation the model achieved inside it ($r = 0.926$); these are different quantities, so we report both rather than their ratio.

### 修正 3：人体测量敏感性 4.2/1.8 → 8.1/3.0，结论方向反转

**原文（S5）**：物理模型对 ±20 kg 体质量变化的 RMSE 波动为 4.2 N·m（CV 8.3%），对 ±0.15 m 身高为 1.8 N·m（CV 3.6%），"moderately robust…supporting applicability across individuals without subject-specific parameterisation"。

**复算**（无 GBM，与 S5 声明口径一致：97 trials / 49,002 帧，基线 pooled 51.5678 与旧 JSON 完全一致）：
- 体质量 SD = **8.06 N·m (CV 15.55%)**
- 身高 SD = **2.96 N·m (CV 5.80%)**
- 极端组合最大 **+18.07 N·m (35.0%)**

**机制**：当前引擎的膝力矩与体重**严格成正比**（40.49/55 = 55.07/74.8 = 69.94/95 = 0.7362），故 ±20 kg 必然产生约 ±27% 的力矩变化。论文原值需要"GRF 不随体重缩放"的旧版引擎，该版本不在仓库中。

**改后**：S5 结论由"moderate robustness / 支持无需个体化参数"改为"**not robust / 支持个体化标定**"，主文引用句同步。

**这一改动与全文核心结论一致**：原文暗示管线无需个体化参数，与"个体化载荷标定才是前提"的主论点存在张力；改后两者统一。

---

## 四、7 处真错误的修正（全在中文稿）

子代理报出 4 处，复核时又发现 3 处同类错误。**全部为 AB07 的旧缺陷运行值**（该次运行把 AB06 的人体测量参数用到了 AB07 上）。

| 位置 | 原值 | 改为 | 权威值 |
|---|---|---|---|
| 全稿正文 | RMSE = 30.91 ± **12.11**、r = **0.079** | ± 9.09、0.081 | 30.909 ± 9.086、0.0808 |
| 全稿表格 | AB07 行 r = **0.079** | 0.081 | 同上 |
| 全稿局限性 | r = **0.079**±0.225 | 0.081±0.225 | 同上 |
| 全稿讨论 | r 从 0.283 降至 **0.079** | 0.081 | 同上 |
| 全稿结论 | 0.283→**0.079** | 0.283→0.081 | 同上 |
| 短稿正文 | ± **12.11**、r = **0.079** | ± 9.09、0.081 | 同上 |
| 短稿表格+讨论 | r = **0.079**（2 处） | 0.081 | 同上 |

**关键区分**：`$0.079 \\cdot M_{{\\text{{net}}}} + 5.73$`（两参数仿射的斜率）是**正确值**，与 AB07 的 r 值恰好同为 0.079，已刻意保留、未误改。

---

## 五、新增 Figure 8（七例汇总图）

针对"论文图件只展示 AB06 的 97 个 trial（占七例 690 个 trial 的 14%）"这一呈现缺陷，新增：

- 脚本：`experiments/make_fig7_seven_subjects.py`（数据直接读 `per_subject_evaluation_true_demographics.json`，未硬编码）
- 输出：`experiments/figures/fig8_seven_subject_summary.{{pdf,png,tiff}}`
- 内容：7 例 × 3 根柱（未校正物理模型 / +GBM 校正 / 常数预测器），y 轴 pooled frame-level RMSE
- 图注 63 词，含 7/7 下降、平均 51.7%、常数预测器 6/7、AB10 例外、冻结未重训
- 编号变化：新图为 Figure 8，原跨 trial 图顺延为 Figure 9

为抵消字数，`Additional Limitations` 由 686 词压缩至 591 词（删除与 Methods/Results 重复的 2.21°、geometry-mesh 复述及冗词，未删任何论断事实）。

---

## 六、本轮结束时的状态

```
编译       5 份全绿：34 / 3 / 6 / 34 / 23 页，0 错误 0 未定义引用
PDF 完整性  5 份全部含 %%EOF
新鲜度      全部 PDF 均新于其源文件
核验套件    13 PASS / 0 FAIL
正文        11,968 / 12,000
摘要          350 / 350
中英往返    缺失 0 项
阻塞项      17（全部为 git / Zenodo 链，需作者账号）
```

---

## 七、仍无法核验的项目（如实记录）

1. **22.85 的原始出处**——已排除联合置换、算术和、旧特征路径三种解释；git 仅一个初始 commit，逐特征值从未落盘。该数字已从论文中移除。
2. **4.2/1.8 的原始出处**——需要"GRF 不随体重缩放"的旧版引擎，该版本不在仓库中。该数字已从论文中移除。
3. **"358 trials 均为平地步行"**——AB06 的 trial 目录不携带活动标签，只能用 ROM/峰力矩代理判断（`main.tex:97` 已自述）。数字可复现，标签不可核验。
4. **验证子集为帧级随机 10%，非 trial 独立**——论文亦未声称 trial 独立，但读者可能误解。

---

## 八、给后续的提示

- 本轮所有修正均以"可复现"为准入标准：凡不能由 `experiments/results/` 下的 JSON 复算的数字，一律视为不可信并修正或移除。
- 若将来重跑任何分析，**务必落盘 JSON**。本轮 5 类数字之所以无法核验，根源就是当初只打印到 stdout 而没有保存。
- 若找到旧版引擎，可回溯确认 4.2/1.8 的来源；否则该分析应视为"已由当前引擎的复算结果取代"。
"""

out = MF / "修订台账_第3轮_数字核验.md"
out.write_text(DOC, encoding="utf-8")
print("wrote:", out)
print("chars:", len(DOC))
