# 论文复现指南 / Reproducibility Guide

本文档说明如何从原始数据（AddBiomechanics AB06 `.b3d`）复现论文中的全部数字。

> **权威结果文件**：`experiments/results/final_analysis.json`
> （对应论文正文：RMSE 26.78 N·m、WAI 0.993、r 0.226、利用率 23.5%、GBM 改善 49.7%）

---

## 0. 环境要求

论文分析分两个环境运行（历史原因：Windows 桌面应用 venv 无 `nimblephysics`）：

| 环境 | 用途 | 依赖 |
|------|------|------|
| **Windows `.venv`** | 主分析（训练模型 + Tier 1/2/3） | 见 `requirements-analysis.txt` |
| **WSL** | 仅 `.b3d` 原始数据读取（提取 + GRF 实测） | 需 `pip install nimblephysics` |

> ⚠️ **scikit-learn 版本敏感**：加载 `gbm_correction_heldout.pkl` 时的 sklearn 版本必须与训练时一致，否则 pickle 反序列化报错（`CyHalfSquaredError` 等）。建议在训练环境执行 `pip freeze > requirements-analysis.lock.txt` 锁定精确版本。

---

## 1. 数据流

```
原始 .b3d                     中间 CSV                        模型                    权威 JSON
open source data/AB06/     →   run_addbiomech/ab06_trials/  →  gbm_correction_        →  final_analysis.json
  AB06_split0..4.b3d           AB06_splitX/trial_N/*.csv        heldout.pkl
      │ (Step 1, WSL)              │ (Step 2, 训练)                 │ (Step 3, 主分析)
      └────────────────────────────┴───────────────────────────────┘
```

目录结构（Step 1 产物）：
```
experiments/results/run_addbiomech/ab06_trials/
├── AB06_split0/
│   ├── trial_0/  AB06_split0_kinematics.csv  +  AB06_split0_dynamics.csv
│   ├── trial_1/  ...
│   └── ...
├── AB06_split1/ ...
├── AB06_split2/ ...   ← 训练集
├── AB06_split3/ ...   ← 训练集
└── AB06_split4/ ...   ← 训练集
```
- `*_kinematics.csv`：关节角度（OpenSim IK 参考，弧度）
- `*_dynamics.csv`：金标准逆动力学膝力矩（N·m）

**Split 划分（严格 held-out）**：
- 训练集 = `AB06_split2/3/4`
- 评估集 = `AB06_split0/1`（97 个平地步行 trial，峰值膝力矩 < 150 N·m）

---

## 2. Step 1 — 提取（WSL，可跳过）

产物 `run_addbiomech/ab06_trials/` 已存在，冷启动复现可跳过此步。如需从原始 `.b3d` 重新提取：

```bash
# 在 WSL 中，项目根目录
pip install nimblephysics
python experiments/extract_all_ab06_trials.py \
    --b3d_dir "/mnt/e/muscle/ke9.0/open source data" \
    --output_dir experiments/results/run_addbiomech/ab06_trials
```

---

## 3. Step 2 — 训练 held-out GBM 模型（Windows .venv）

```bash
# 项目根目录，Windows .venv
.venv\Scripts\python.exe experiments\train_correction_model.py \
    --data_dir experiments/results/run_addbiomech/ab06_trials/AB06_split2 \
    --data_dir experiments/results/run_addbiomech/ab06_trials/AB06_split3 \
    --data_dir experiments/results/run_addbiomech/ab06_trials/AB06_split4 \
    --output core/models/gbm_correction_heldout.pkl
```

> `--data_dir` 精确控制训练 split，保证与评估集（split0/1）严格无泄漏。
> 模型为 `HistGradientBoostingRegressor`（15 个特征，残差 = 金标准 − 物理模型）。

---

## 4. Step 3 — 主分析（Windows .venv）

> **⚠️ 必须设置 UTF-8 输出编码**，否则脚本在打印 `✗` 字符时会抛
> `UnicodeEncodeError: 'gbk' codec can't encode character '\u2717'`，
> **分析会跑完但结果不落盘**（exit code 1）。

```powershell
cd <项目根目录>            # 即 kneeAI-ERAS/
$env:PYTHONIOENCODING = "utf-8"
.venv\Scripts\python.exe experiments\run_final_analysis.py
```

输出：`experiments/results/final_analysis.json` + `experiments/figures/fig7_cross_trial.png`

**可复现性已验证**：以当前代码与 `gbm_correction_heldout.pkl` 重跑，
生成的 `final_analysis.json` 与此前存档版本 **SHA256 完全相同**
（`7AD7D0F39DEDAC68…`），88 个标量字段全部一致——即**逐字节可复现**。

## 5. Step 4 — 生成论文图表

```powershell
$env:PYTHONIOENCODING = "utf-8"
.venv\Scripts\python.exe experiments\generate_all_figures.py
```

> **⚠️ 2026-09 修订**：该脚本此前存在两处缺陷，会导致**图内数字与正文不符**：
> 1. 第 17/130 行指向 `run_final_heldout_v2/`（目录不存在）与 `run_final_heldout/`（旧数字 26.335/0.2196）；
> 2. 调用 `engine.process()` 时**未传入 `hip_angles_deg` / `ankle_angles_deg`**——
>    而这两个关节角是 GBM 的**输入特征**（`biomech_engine.py:1397-1400`，缺失时以 `zeros_like` 代替），
>    导致 GBM 预测退化（Fig 3 回归线曾显示 `y=0.061x+20.8`，正确值为 `0.091x+6.47`）。
>
> 两处均已修正：现在脚本从 `final_analysis.json` 读取全部权威标注，
> 并以与 `run_final_analysis.py` 完全一致的参数（`PATIENT`、`position="站立"`、
> `gait_speed_ms=1.2`、传入 hip/ankle）重建引擎。

---

## 5. 辅助验证

```bash
# Tier 1 运动学保真度（Windows .venv）
.venv\Scripts\python.exe experiments\run_tier1_validation.py
# → tier1_kinematic_validation.json

# GRF 估计 vs 实测（WSL，需 nimblephysics）
wsl python3 experiments/grf_validation.py
# → grf_validation.json
```

### 5b. 消融实验（论文 §2.9 / §3.7 与表 1）

按顺序运行；第一个脚本会生成 `_engine_feature_cache.npz`，后两个复用该缓存。
全部使用 Python 3.8.10 + scikit-learn 1.3.2，随机种子统一为 42，
划分与主模型完全一致（`train_test_split(test_size=0.10, random_state=42)`）。

```bash
# 纯 ML 对照 + 波形指标 + 常数预测器对照 + 置换特征重要性（约 90 s）
.venv\Scripts\python.exe experiments\ablation_engine_features.py
# → results/ablation_engine_features.json

# 对称对照（仅物理特征）+ 训练/推理特征偏斜量化
.venv\Scripts\python.exe experiments\ablation_symmetric_control.py
# → results/ablation_symmetric_control.json

# 线性基准（2 参数 OLS 对 M_net）
.venv\Scripts\python.exe experiments\ablation_linear_baseline.py
# → results/ablation_linear_baseline.json

# 标定路线检验（一次标定能否替代 GBM）
.venv\Scripts\python.exe experiments\ablation_calibration_route.py
# → results/ablation_calibration_route.json
```

结论摘要见 `manuscript_frontiers/消融实验报告_纯ML对照与特征重要性.md`。

**四个必须注意的坑（都已踩过并修正）**：

1. `biomech_engine.process()` 返回的 `torque_net` **已包含** GBM 校正。
   若要构造训练目标 `residual = GT − M_net`，必须另跑一次
   `correction_model=None` 的引擎取未校正值。
2. **引擎推理时的特征与 `train_correction_model.py` 训练时的特征不同**：
   引擎用平滑后角度算 `omega`/`alpha`（`biomech_engine.py:1396-1421`），
   训练脚本用原始角度 + `np.gradient`。消融必须用**引擎自身**的特征构造，
   否则留出域 RMSE 会得到 21.88 而非论文的 24.53 / 26.78。该偏斜的实际
   代价经量化仅 0.004 N·m（运动学特征本就近乎不起作用），属代码整洁问题。
3. 置换重要性**不得**在拟合子集上计算（会高估）。主口径为拟合时未见的
   10% 留出子集（15,658 帧）。
4. `permutation_importance(..., n_jobs=-1)` 在本机触发 joblib
   `_count_physical_cores` 子进程失败（不影响结果，但打印堆栈）；
   消融脚本统一改用 `n_jobs=1`。

**结果口径警告**：本数据的 pooled RMSE 由 +38.96 N·m 的系统性偏置主导，
一个返回参考均值的**常数预测器**即可达到 21.75 N·m，低于所有拟合模型。
因此 pooled RMSE 不能单独作为波形准确性指标；论文表 1 同时报告
WAI 与逐 trial OLS 斜率。`results/archive/` 内为已取代的早期消融产物
（`ablation_pureml_importance.json`、`ablation_published_protocol.json`），
仅作溯源，勿引用。

---

## 6. 权威数字 ↔ JSON 字段对照

| 论文数字 | 值 | JSON 路径 |
|---|---|---|
| Tier 2 RMSE | 26.78 ± 7.38 N·m | `final_analysis.json → trial_level.rmse_mean_Nm / rmse_std_Nm` |
| WAI（波形一致性） | 0.993 ± 0.005 | `trial_level.icc_waveform_mean / _std` |
| Pearson r（帧级均值） | 0.226 ± 0.208 | `trial_level.pearson_r_mean / _std` |
| 无 GBM 基线 RMSE | 53.22 ± 15.53 N·m | `baseline_no_gbm.rmse_mean_Nm / rmse_std_Nm` |
| GBM 改善率 | 49.7% | `baseline_no_gbm.gbm_improvement_pct` |
| 基线 peak_est / GBM peak_est / peak_gt | 142.3 / 55.9 / 75.9 N·m | `baseline_no_gbm.peak_est_mean_Nm` / `trial_level.peak_est_mean_Nm` / `peak_gt_mean_Nm` |
| 复合指数 / Quad / Ham | 42.2 / 44.3 / 42.2（/100） | `tier3.composite_mean / quad_mean / ham_mean` |
| 步行利用率 | 23.5 ± 8.5% | `tier3.walking_utilisation_pct_mean / _std` |
| 跨 trial r（trial-peak） | 0.344 | `cross_trial.trial_peak.pearson_r` |
| 跨 trial r（trial-mean ext） | 0.383 | `cross_trial.trial_mean_ext.pearson_r` |
| 跨 trial r（trial-mean） | −0.225 | `cross_trial.trial_mean.pearson_r` |
| Pooled BA bias / LoA | 1.82 / [−46.1, 49.8] N·m | `pooled_frame_level.bias_Nm / loa_lower / loa_upper` |
| GRF 峰值比（AB06 / AB07） | 0.92 / 0.87 | `grf_validation.json` |

---

## 7. 历史/过时文件（勿引用）

| 文件 | 状态 |
|---|---|
| `results/run_final_heldout/*.json` | 旧代码产物（RMSE 26.335），无法用当前代码复现。**权威文件为 `final_analysis.json`** |
| `results/run_final_heldout/OLD_2026-06_*.json` | 同上，显式归档的旧产物 |
| `results/run_final_heldout_v2/` | **该目录不存在**（图脚本曾误指向它，已修正） |
| `results/run_verify/*.json` | 当前代码验证运行（与 `final_analysis.json` 一致） |
| `results/run_addbiomech_clean/*.json` | **训练含评估 split 的早期运行**，科学上不可用 |
| `core/models/gbm_correction_heldout.pkl` | ✅ **唯一权威模型**（严格 held-out，训练集 = AB06 split2–4，358 trials） |

### 关于 `gbm_correction.pkl`

> **⚠️ 2026-09 修订说明**：本节此前把 `core/models/gbm_correction.pkl` 标注为"泄漏版模型（训练含评估 split），科学上错误，勿用"，并把 `gbm_correction_heldout.pkl` 标注为与之不同的"权威模型"。
>
> **该表述有误**：两个文件的实际内容**逐字节相同**（SHA256 均为 `F9883341…7694`）。它们是同一模型的副本，而非两个不同的模型。
>
> **模型本身经独立验证是合规的**：解包 `gbm_correction_heldout.pkl` 得到的训练元数据为
> `n_trials = 358`、`data_filter = "levelground walking only (excl. treadmill/ramp/stair)"`，
> 与从原始 CSV 独立复算的 split2+3+4 通过筛选的 trial 数 **358 完全一致**
> （全部 5 个 split 共 455 个通过筛选，故 358 不可能是全量数据）。
> **即：训练集 = split2–4，评估集 = split0–1，两者不相交，数据泄漏不成立。**
>
> **已采取的处理**：`gbm_correction.pkl` 为历史副本，不再使用；如需清理可直接删除。仓库中**不含**任何训练于评估 split 的模型。
> 复现请使用 `gbm_correction_heldout.pkl`，并按第 3 节命令重新训练可得到等价产物。

---

## 8. 关键方法学口径

- **WAI**（waveform agreement index）：逐 trial 波形相似度，自定义公式（非 Koo & Li ICC）。定义见 `run_final_analysis.py → per_trial_waveform_icc()`。
- **ICC(2,1)**：仅用于跨 trial 分析，标准 Koo & Li 2016 公式，见 `icc_2_1_pingouin()`（手写实现，不依赖 pingouin 包）。
- **GT 方向约定**：OpenSim flexor-positive → 临床 extensor-positive（`gt = -dynamics["knee_angle_r"]`）。
- **利用率分母**：AB06 估算最大等速力矩 239.4 N·m（ACSA 模型，与 Tier 3 的 3.20 N·m/kg 同源）。
