# -*- coding: utf-8 -*-
"""append_batchB_record.py — 报告追加 Batch B（部分）执行记录"""
import io

P = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\投稿前全稿审计_2026-11-14.md"
t = io.open(P, encoding="utf-8").read()

add = """

---

## 17. Batch B（部分）执行记录（2026-11-15 23:00）

### 17.1 新发现（已核实）：AB07 人口学溯源与实际不符

审计中读取 `experiments/results/b3d_header_audit.json`（由 `read_b3d_header.py` 直接解析 b3d 头部）与 `verify_header_vs_paper.py`，实测：

| 文件 | b3d header sex | height | mass | age |
|---|---|---|---|---|
| AB06 | male | 1.80 m | 74.8 kg | 20 |
| AB07 | **male** | 1.65 m | **55.3 kg** | 20 |

- 原稿 Methods/Table 2 写 **AB07 = female, 55 kg, 1.65 m**；Discussion 还写“已与 header 核对一致；header 的 male 不可靠”。
- `evaluate_all_subjects.py` 的 `FALLBACK_DEMOGRAPHICS` 注释明确写：AB07 参数来源是 **“main.tex (paper-reported)”**，即**论文回填、循环引用**，不是数据溯源；`subject_info.json` 对 AB07 缺失。
- 敏感性（已跑，输出 `experiments/audit_2026-11-14/ab07_demographic_sensitivity.json`）：
  - 固定 mass/age 时，**female 与 male 输出完全相同**（pooled 31.73、peak 86.1、ICC 0.055、r 0.093）；
  - age 20 vs 28 对 AB06 输出**完全相同**（pooled 51.57/24.53、trial 26.78、ICC 0.144、r 0.1358）；
  - mass 55.0 → 55.3：pooled RMSE **31.57 → 31.73**、peak **85.6 → 86.1**。
- **结论**：sex/age 不影响结果；mass 0.3 kg 影响很小（数值不变结论）。但原稿“female”“已核对一致”的表述不成立，必须改。

### 17.2 处理（已执行，保守方案）

1. Methods / Table 2 图注 / Results 删除 AB07 的 “female,”（保留 55 kg、1.65 m、BMI 20.2）。
2. Discussion 溯源段重写：写明 b3d header 的 AB06/AB07 实测值；AB07 用 55 kg（header 55.3，0.3 kg 差异对 pooled RMSE 影响 0.16 N·m、peak 0.5 N·m）；header sex 为 male、age 为 20；分析配置用 female，但 male/female 输出相同、age 20/28 输出相同，故不影响结果（S3）。
3. S3 增补 sex/age 敏感性句。
4. **Bade 80.0%**：PMC 全文（PMC3164265）查不到 80.0%；Table 2 归一化力矩 1.3→1.1 ≈ 84.6%。按“保守可核”处理：删去 3 个月 80.0%，改为 “approaches preoperative levels by 3 months and returns to them by 6 months”；保留已核实的 55.9%、44.1%、36.1%±24.7%、40.9%±23.1%。
5. 为控制字数，精简 Discussion 中与 Liu 2025 不可比的一段（约 −45 词）。

### 17.3 当前状态

| 指标 | Batch A 后 | Batch B（部分）后 |
|---|---:|---:|
| 页数 | 30 | 30 |
| 摘要 | 345 | 345 |
| 正文 | 11,921 | **11,933**（余 67） |
| 补充材料 | 10 页 / 213 KB | 10 页 / 213 KB（overfull 0） |
| 内部核验 | 47/47 | 47/47 全过 |
| 闸门 | 18 BLOCK | 18 BLOCK（C1/C5 占位符 + C7 git + 归档中文版） |

### 17.4 仍未完成（必须你提供）

1. **AI 使用**：工具名称/版本/模型/来源/用途（Frontiers 要求写全），用于 Generative AI Statement + Acknowledgements。
2. **伦理**：伦理委员会全名、豁免/批号与日期；原始数据知情同意基础（Camargo/AddBiomechanics）。
3. **AB07 决策**：当前用保守方案（不宣称 female，说明 header sex 冲突且无影响）。若你有外部证据证明 AB07 为 female（如原始实验室记录/Camargo 受试者表），告诉我，我保留/补引用；若确认按 header 用 male + 55.3 kg，需要重跑 LOSO/七例并更新一串数字（工作量大，但可做）。
4. **Bade 80.0%**：若你手头原文确有 80.0%，发我，我恢复并标注出处；否则保持现状（删 3 月百分比）。
5. **仓库/DOI**：GitHub 用户名 + Zenodo（Batch C）。

### 17.5 评分变化（估计）

- 科学内容 62/70 → **66/70（~94%）**（AB07 溯源透明化、Bade 去除未核实数字；若按 header male/55.3 全面重算可到 68）。
- 合规与行政 17/30 → **17/30**（AI/伦理/数据代码仍缺）。
- **总分约 83/100**；完成 AI/伦理 + Batch C 后预计 **92–95**。
"""

assert "Batch B（部分）执行记录" not in t
io.open(P, "w", encoding="utf-8", newline="\n").write(t + add)
print("audit report updated")
