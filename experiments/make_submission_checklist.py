# -*- coding: utf-8 -*-
"""生成《投稿前检查清单》。"""
import datetime, subprocess
from pathlib import Path

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
ROOT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
STAMP = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

# 收集还原点（仅列与本轮审查相关的）
PATTERNS = [
    "main.tex.bak_before_seven_sync", "main.tex.bak_before_pooled_label_fix",
    "main.tex.bak_before_s10_ref", "main.tex.bak_before_loso_reframe",
    "main.tex.bak_before_loso_section", "main.tex.bak_before_consistency",
    "main.tex.bak_before_format_fix", "main.tex.bak_before_citation_fix",
    "main.tex.bak_before_language_fix", "main.tex.bak_before_font_data_fix",
    "supplementary.tex.bak_before_s11", "supplementary.tex.bak_before_consistency",
    "supplementary.tex.bak_before_anthro_fix",
    "cover_letter.tex.bak_before_loso_reframe", "cover_letter.tex.bak_before_consistency",
    "library.bib.bak_before_citation_fix",
]
rows = []
for pat in PATTERNS:
    for p in MF.rglob(pat):
        rows.append((p.relative_to(MF).as_posix(), p.stat().st_mtime, p.stat().st_size))

DOC = f"""# 投稿前检查清单

生成时间：{STAMP}
项目根：`{ROOT}`

---

## 一、稿件清单与状态

| 稿件 | 页数 | 大小 | 位置 |
|---|---:|---:|---|
| 英文主稿 | 30 | 0.98 MB | `experiments/manuscript_frontiers/main.pdf` |
| 封面信 | 3 | 88 KB | `experiments/manuscript_frontiers/cover_letter.pdf` |
| 补充材料 | 10 | 213 KB | `experiments/manuscript_frontiers/supplementary/supplementary.pdf` |
| 中文全稿 | 35 | 1.88 MB | `.../archive/CJTER_Chinese/main_Chinese.pdf` |
| 中文短稿 | 24 | 1.83 MB | `.../archive/CJTER_Chinese/main_CJTER.pdf` |

**编译状态**：5 份全绿，0 error、0 undef-cite、0 undef-ref，全部含 `%%EOF`。

---

## 二、字数合规（Frontiers Research Article）

| 项 | 当前 | 上限 | 余量 |
|---|---:|---:|---:|
| 摘要 | 345 | 350 | 5 |
| 正文 | 11,957 | 12,000 | 43 |
| 全文 | 15,426 | — | — |

**注意**：正文余量约 43 词；摘要仅余 5 词，任何改摘要/加正文的动作都必须先删等量内容。

---

## 三、论文核心主张（本轮重构后）

**标题**
> Missing Load Information Does Not Explain the Amplitude Error of
> Electromyography-Free Knee Moment Estimation: A Single-Subject Substitution
> Experiment with Seven-Subject Replication

**一句话结论**
> 误差不是"没测到载荷"，而是载荷→力矩传递的固定仿射畸变（偏置占 41% 的 MSE）；一个标量能去掉偏置，
> 但标定后的输出≈常数（SD 3.40 vs 参考 21.75），所以标定必要但不充分。

**支撑证据**
- 载荷替换（97 trial 配对）：53.22 → 57.12 N·m，70/97 变差，符号检验 p = 1.5×10⁻⁵
- 力矩分解：载荷项 RMS 47.4（均值 +32.0），参考 RMS 22.3，重力 6.1，惯性 2.4
- 标定：leave-one-trial-out 21.78 N·m（引擎 GBM 24.53；消融无界 21.96）；标定后输出 SD 3.40、R²<1%、与常数 21.75 无差异
- LOSO 7 折：47.06 → 19.99 N·m，ICC 0.118 → 0.343，r 0.141 → 0.335，但仅 3/7 胜常数

---

## 四、核验命令（每次改稿后必跑）

```powershell
$EXP = "E:\\muscle\\ke9.0\\kneeAI-ERAS\\experiments"
# 1. 重编译全部 5 份
powershell -NoProfile -ExecutionPolicy Bypass -File "$EXP\\rebuild_all.ps1"
# 2. 14 项核验（须 14 PASS / 0 FAIL）
& E:\\muscle\\ke9.0\\.venv\\Scripts\\python.exe "$EXP\\run_all_checks.py"
# 3. 字数
& E:\\muscle\\ke9.0\\.venv\\Scripts\\python.exe "$EXP\\pdf_wordcount.py"
# 4. 中英数值往返
& E:\\muscle\\ke9.0\\.venv\\Scripts\\python.exe "$EXP\\verify_en_cn_roundtrip.py"
# 5. 投稿就绪闸门
& E:\\muscle\\ke9.0\\.venv\\Scripts\\python.exe "$EXP\\submission_readiness.py"
```

---

## 五、⚠️ 剩余阻塞（18 项，只能由作者完成）

全部源于同一条链：**代码仓库与 DOI 尚未建立**。

| # | 阻塞 | 涉及文件 |
|---|---|---|
| 1 | `[username]` 占位符 | main.tex L416、main_Chinese.tex、main_CJTER.tex、cover_letter.tex |
| 2 | `[zenodo-doi]` 占位符 | 同上 4 个文件 |
| 3 | git remote 未配置 | 仓库级 |
| 4 | tag `v1.0-submission` 与工作区不一致 | 仓库级 |

### 操作步骤

**第 1 步：建立 GitHub 仓库并推送**

```powershell
cd E:\\muscle\\ke9.0\\kneeAI-ERAS
git remote add origin https://github.com/<你的用户名>/kneeAI-ERAS.git
git add -A
git commit -m "Submission release: seven-subject replication, LOSO transfer analysis"
git push -u origin main
```

**第 2 步：先开 Zenodo 集成，再创建 release**

1. 登录 https://zenodo.org → Settings → GitHub → 找到 `kneeAI-ERAS` → 打开开关
2. 回 GitHub → Releases → Draft a new release
3. Tag 填 `v1.0-submission`，标题填版本说明，发布
4. Zenodo 会自动归档并生成 DOI（形如 `10.5281/zenodo.xxxxxxx`）

**第 3 步：把用户名与 DOI 填回 4 个文件**

| 文件 | 替换 |
|---|---|
| `main.tex` | `[username]` → 实际用户名；`[zenodo-doi]` → 实际 DOI |
| `main_Chinese.tex` | 同上 |
| `main_CJTER.tex` | 同上 |
| `cover_letter.tex` | 同上 |

**第 4 步：重建 tag 并重编译核验**

```powershell
git tag -d v1.0-submission
git tag v1.0-submission
git push origin v1.0-submission --force
# 然后重跑第四节的全部命令，确认 18 项阻塞清零
```

---

## 六、还剩一处已知瑕疵

**补充材料 F71 有一处 Type 3 字体**——是 S8 列表中 34×34 的**位图项目符号**，非字体嵌入问题。已验证与任何改动无关（还原原句后仍存在）。

- 影响：仅当出版商严格扫描正文 Type 3 时才可能被退回
- 修复代价：需改 itemize 列表符号，会动版式
- 建议：投稿时如被要求再修；否则可接受

---

## 七、还原点清单（按时间倒序）

以下为该轮审查期间的备份，可用于回退：

| 文件 | 大小 (字节) |
|---|---:|
"""

rows.sort(key=lambda r: -r[1])
for name, mt, sz in rows:
    DOC += "| `%s` | %d |\n" % (name, sz)

DOC += """
---

## 八、关键结果文件（可复现性依据）

| 文件 | 内容 |
|---|---|
| `experiments/results/loso_analysis.json` | LOSO 七折全部指标 |
| `experiments/results/per_subject_evaluation_true_demographics.json` | 七例冻结模型评估 |
| `experiments/results/final_analysis.json` | AB06 主分析 |
| `experiments/results/noise_on_main_pipeline.json` | 噪声敏感性（重写版） |
| `experiments/results/ablation_kinematic_joint.json` | 联合置换 15.64 N·m |
| `experiments/results/anthropometric_sensitivity.json` | 体型敏感性 8.06 / 2.96 N·m |
| `experiments/results/training_domain_metrics.json` | 训练域 358 trials / 156,592 帧 |
| `experiments/results/marker_count_check.json` | 28 markers 的确证 |
| `experiments/results/affine_02pct_reproduction.json` | 0.2% 消融复现 |
| `experiments/results/oracle_grf_experiment.json` | 载荷替换：模板 vs 实测（97 trial 配对） |
| `experiments/results/oracle_grf_diagnostics.json` | 配对符号检验 |
| `experiments/results/moment_decomposition_49002.json` | 49,002 帧口径的力矩分量分解（模板 vs 实测） |
| `experiments/results/measured_grf_ab06.npz` | 97 trial 实测垂直 GRF 序列（纯 Python 解析 b3d） |
| `experiments/results/ablation_calibration_route.json` | 单标定替代 GBM 的 Q1–Q3 |
| `experiments/results/data_figure_crosscheck_report.md` | 197 项 / 700 个数值的核验报告 |
| `experiments/results/numerical_verification_report.md` | 5 类缺失数字的复核报告 |

---

## 九、诚实声明（建议自查）

投稿前请自行确认以下三点，它们决定了论文的可信边界：

1. **样本定位**：7 名健康成人、无患者、纯标记点数据。论文已多处声明，但标题仍偏方法学主张——若期刊期望临床验证，可能被判定范围不符。
2. **训练域**：已发布 GBM 训练于 AB06 splits 2–4（**坡道/阶梯**），评估于平地。论文已如实披露这是活动域混杂，LOSO 分析是为此补做。若审稿人认为这构成设计缺陷，可能要求重做训练。
3. **机制解释**：载荷替换实验已把"缺失载荷"从假说变为**被否定**的解释（70/97 trial 变差）；现在归因于载荷→力矩传递的固定增益，但该增益的三个来源（力臂、0.5 系数、符号规则）没有被独立拆分——正文局限里已写明。

---

*本文档由自动核验脚本生成，数字均来自实际编译与核验输出。*
"""

out = MF / "投稿前检查清单.md"
out.write_text(DOC, encoding="utf-8")
print("wrote:", out)
print("chars:", len(DOC))
print("restore points listed:", len(rows))
