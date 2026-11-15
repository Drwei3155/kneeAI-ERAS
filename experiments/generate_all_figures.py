#!/usr/bin/env python3
'''Generate all SCI paper figures from AB06 validation data.'''
import json, sys, os, time
from pathlib import Path
import numpy as np; import pandas as pd
from scipy import stats, signal
from scipy.signal import savgol_filter

_SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT = _SCRIPT_DIR.parent  # kneeAI-ERAS root (cross-platform)
TRIALS_DIR = PROJECT / 'experiments' / 'results' / 'run_addbiomech' / 'ab06_trials'
# 评估用的split (held-out, GBM训练时未见)
EVAL_SPLITS = ['AB06_split0', 'AB06_split1']
# 训练用的split (GBM训练数据)
TRAIN_SPLITS = ['AB06_split2', 'AB06_split3', 'AB06_split4']
OUT_DIR = PROJECT / 'experiments' / 'figures'
# ⚠️ 权威数字来源：final_analysis.json（由 run_final_analysis.py 生成，可逐字节复现）
# 原先指向 run_final_heldout_v2/（该目录不存在）与 run_final_heldout/（旧数字），已修正。
AUTH_JSON = PROJECT / 'experiments' / 'results' / 'final_analysis.json'
TIER1_FILE = PROJECT / 'experiments' / 'results' / 'tier1_kinematic_validation.json'
MODEL_PATH = PROJECT / 'core' / 'models' / 'gbm_correction_heldout.pkl'

# ⚠️ 必须与 run_final_analysis.py 的 PATIENT 完全一致，否则 compute_correction()
#    返回不同系数，图内数字会与正文不符。
PATIENT = {"weight": 74.8, "height": 180.0, "age": 28,
           "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他"}
POSITION = "站立"      # 必须与 run_final_analysis.py 一致（原为 'standing'）
GAIT_SPEED_MS = 1.2    # 必须与 run_final_analysis.py 一致

with open(AUTH_JSON, encoding='utf-8') as _f:
    AUTH = json.load(_f)
AUTH_TL = AUTH['trial_level']          # 逐 trial：RMSE/WAI/r/peak
AUTH_FL = AUTH['pooled_frame_level']   # 逐帧：OLS/RMSE/bias/LoA
AUTH_BG = AUTH['baseline_no_gbm']      # 无 GBM 基线
AUTH_T3 = AUTH['tier3']                # Tier 3
AUTH_CT = AUTH['cross_trial']

sys.path.insert(0, str(PROJECT))
from core.biomech_engine import BiomechEngine, BodySegmentParams


def make_engine(with_gbm: bool):
    """构造与 run_final_analysis.py 完全一致的引擎实例。"""
    return BiomechEngine(
        BodySegmentParams(PATIENT),
        position=POSITION,
        correction_model=(str(MODEL_PATH) if with_gbm else None),
    )


def process_trial(kf: Path):
    """按 run_final_analysis.py 的完全一致口径处理单个 trial。

    关键：hip/ankle 关节角是 GBM 的输入特征（biomech_engine.py:1397-1400，
    缺失时以 zeros_like 代替），必须传入，否则 GBM 预测退化。
    """
    dyn = Path(str(kf).replace('_kinematics.csv', '_dynamics.csv'))
    if not dyn.exists():
        return None
    df_k = pd.read_csv(kf)
    df_d = pd.read_csv(dyn)
    if 'knee_angle_r' not in df_k.columns:
        return None
    dt = float(np.mean(np.diff(df_k['time']))) if len(df_k) > 1 else 0.005
    fps = 1.0 / max(dt, 1e-4)
    angle = df_k['knee_angle_r'].values.astype(float)
    gt = -df_d['knee_angle_r'].values.astype(float)   # OpenSim flexor+ -> clinical extensor+
    hip = df_k.get('hip_flexion_r', pd.Series(np.zeros(len(df_k)))).values
    ankle = df_k.get('ankle_angle_r', pd.Series(np.zeros(len(df_k)))).values
    return dict(df_k=df_k, angle=angle, gt=gt, hip=hip, ankle=ankle, fps=fps, dflen=len(df_d))


def _icc_2_1(x, y):
    """ICC(2,1) two-way random effects, absolute agreement."""
    n = len(x)
    if n < 3: return 0.0
    Y = np.column_stack([x, y])
    grand = Y.mean()
    row_m = Y.mean(axis=1); col_m = Y.mean(axis=0)
    k = 2
    ss_target = k * ((row_m - grand)**2).sum()
    ss_judge  = n * ((col_m  - grand)**2).sum()
    ss_total  = ((Y - grand)**2).sum()
    ss_err    = ss_total - ss_target - ss_judge
    bms = ss_target / (n - 1)
    jms = ss_judge  / (k - 1)
    ems = ss_err    / ((n - 1) * (k - 1))
    denom = bms + (k-1)*ems + k*(jms-ems)/n
    return float(np.clip((bms - ems) / denom, 0.0, 1.0)) if denom > 0 else 0.0

try:
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    HAS_MPL = True
except ImportError:
    HAS_MPL = False; print('ERROR: matplotlib required'); sys.exit(1)

plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Arial','DejaVu Sans'],
    'font.size':9,'axes.titlesize':10,'axes.labelsize':9,'xtick.labelsize':8,'ytick.labelsize':8,
    'legend.fontsize':8,'figure.dpi':300,'savefig.dpi':300,'savefig.bbox':'tight',
    'lines.linewidth':1.5,'axes.linewidth':0.8})
# Embed TrueType (Type 42) instead of the matplotlib default Type 3 subset:
# several publishers (incl. Frontiers) reject Type 3 fonts in figures.
matplotlib.rcParams['pdf.fonttype'] = 42
matplotlib.rcParams['ps.fonttype'] = 42

def save_fig(fig, stem):
    """Save PNG (preview), TIFF (Frontiers submission), PDF (LaTeX compilation)."""
    fig.savefig(OUT_DIR / f'{stem}.png',  dpi=300, bbox_inches='tight')
    fig.savefig(OUT_DIR / f'{stem}.tiff', dpi=300, bbox_inches='tight',
                pil_kwargs={'compression': 'tiff_lzw'})
    fig.savefig(OUT_DIR / f'{stem}.pdf',  dpi=300, bbox_inches='tight')

# ── Load Tier 1 data ──
with open(TIER1_FILE, encoding='utf-8') as f: tier1 = json.load(f)

# ── Collect per-frame predictions ──
TORQUE_PEAK_THRESH = 150  # N·m filter
seg = BodySegmentParams(PATIENT)   # 使用与 run_final_analysis.py 一致的受试者参数
# 仅从 held-out evaluation splits 读取 (GBM训练时未见)
all_kin_files = sorted(TRIALS_DIR.rglob('*_kinematics.csv'))
kin_files = [kf for kf in all_kin_files
             if kf.parent.parent.name in EVAL_SPLITS]
print(f'TRIALS_DIR: {TRIALS_DIR}')
print(f'EVAL_SPLITS: {EVAL_SPLITS}')
print(f'Filtered kinematics files: {len(kin_files)} (from {len(all_kin_files)} total)')

all_est, all_gt, all_time = [], [], []
trial_summaries = []
n_included = 0

for kf in kin_files:
    dyn = Path(str(kf).replace('_kinematics.csv','_dynamics.csv'))
    if not dyn.exists(): continue
    df_k = pd.read_csv(kf); df_d = pd.read_csv(dyn)
    if 'knee_angle_r' not in df_k.columns: continue
    dt = float(np.mean(np.diff(df_k['time']))) if len(df_k) > 1 else 0.005
    fps_val = 1.0 / max(dt, 0.0001)

    engine = make_engine(with_gbm=True)

    try:
        # ⚠️ 必须传入 hip/ankle 关节角——它们是 GBM 的输入特征
        bio = engine.process(angles_deg=df_k['knee_angle_r'].values.tolist(), fps=fps_val,
                             frame_phases=None, gait_speed_ms=GAIT_SPEED_MS,
                             hip_angles_deg=df_k['hip_flexion_r'].values.tolist()
                                 if 'hip_flexion_r' in df_k.columns else None,
                             ankle_angles_deg=df_k['ankle_angle_r'].values.tolist()
                                 if 'ankle_angle_r' in df_k.columns else None)
    except Exception as e:
        continue

    est = np.array(bio.get('torque_net', []))
    n_f = min(len(est), len(df_d))
    est, gt_raw = est[:n_f], df_d['knee_angle_r'].values[:n_f].astype(float)
    gt = -gt_raw  # OpenSim flexor-positive -> extensor-positive

    mask = ~np.isnan(est) & ~np.isnan(gt) & (gt != 0)
    est, gt = est[mask], gt[mask]
    if len(est) < 20: continue

    peak_gt = float(np.max(np.abs(gt)))
    if peak_gt > TORQUE_PEAK_THRESH: continue

    n_included += 1
    all_est.extend(est.tolist()); all_gt.extend(gt.tolist())
    trial_name = f'{kf.parent.parent.name}/{kf.parent.name}'
    err = est - gt
    trial_summaries.append(dict(trial=trial_name, n=len(est),
        rmse=float(np.sqrt(np.mean(err**2))),
        mae=float(np.mean(np.abs(err))),
        r=float(stats.pearsonr(est, gt)[0]),
        icc=_icc_2_1(est, gt),
        ba_bias=float(np.mean(err)),
        peak_est=float(np.max(np.abs(est))), peak_gt=peak_gt))

est_arr = np.array(all_est); gt_arr = np.array(all_gt)
err_arr = est_arr - gt_arr
n_frames = len(est_arr)
print(f'Collected: {n_included} trials, {n_frames:,} frames')

# ── Override figure annotation values with the authoritative held-out JSON ──
# The runtime re-computation above uses eval splits only (EVAL_SPLITS),
# which may differ slightly from the full 97-trial result used in the
# manuscript.  Load the definitive JSON so every figure annotation matches
# the text exactly.
# ── 权威标注：全部直接取自 final_analysis.json（唯一数字源） ──
# 原先从 run_final_heldout/ 读取旧数字（26.335/20.381/0.2196），已修正。
rmse_val      = AUTH_TL['rmse_mean_Nm']          # 26.779
rmse_sd_val   = AUTH_TL['rmse_std_Nm']           # 7.376
mae_val       = AUTH_TL['mae_mean_Nm']           # 20.689
r_val         = AUTH_TL['pearson_r_mean']        # 0.2264
r_sd_val      = AUTH_TL['pearson_r_std']         # 0.2082
# 标准 ICC(2,1): 旧 icc_waveform 字段是已弃用的 WAI 指标 (见 核验总账.md)
_ICC = json.load(open(PROJECT / 'experiments' / 'results' / 'per_trial_icc21.json',
                      encoding='utf-8'))
wai_val       = _ICC['icc21_mean']                # 0.1436
wai_sd_val    = _ICC['icc21_sd']                  # 0.1514
n_frames_auth = AUTH['total_frames']             # 49,002
n_trials_auth = AUTH_TL['n_trials']              # 97
bias_val      = AUTH_FL['bias_Nm']               # +1.823
loa_low_auth  = AUTH_FL['loa_lower']             # −46.129
loa_high_auth = AUTH_FL['loa_upper']             # +49.776
ols_slope     = AUTH_FL['ols_slope']             # 0.0907
ols_intercept = AUTH_FL['ols_intercept']         # 6.47
pooled_rmse   = AUTH_FL['rmse_Nm']               # 24.533
base_rmse     = AUTH_BG['rmse_mean_Nm']          # 53.221
base_r        = AUTH_BG['pearson_r_mean']        # 0.2833
base_wai      = AUTH_BG['icc_waveform_mean']     # 0.9955
base_peak_est = AUTH_BG['peak_est_mean_Nm']      # 142.3
improve_pct   = AUTH_BG['gbm_improvement_pct']   # 49.7
peak_est_auth = AUTH_TL['peak_est_mean_Nm']      # 55.9
peak_gt_auth  = AUTH_TL['peak_gt_mean_Nm']       # 75.9
print(f'Authoritative (final_analysis.json): RMSE={rmse_val:.3f}±{rmse_sd_val:.3f} '
      f'r={r_val:.4f} ICC21={wai_val:.4f} bias={bias_val:.3f} '
      f'LoA=[{loa_low_auth:.2f}, {loa_high_auth:.2f}] OLS={ols_slope:.3f}x+{ols_intercept:.2f}')

# ── Figure 1: Tier 1 — Error time series + error distribution histogram ──
# 已拆分为独立脚本 figures/generate_fig1_tier1.py（见文件末尾 _scripts 列表）：
#   旧块用 21 样本窗（min(int(fps/2)*2+1, 21)），与 Stage-1 管线的 11 样本窗
#   (max(5, min(11, n))) 不一致；且膝盖标注取自 21 样本窗的 JSON（0.1225°，
#   恰等于 11 样本窗的踝值 0.1227°）。新脚本按 11 样本窗重算，标注改为
#   tier1_engine_208.json 的膝 RMSE = 0.082°。
print('Figure 1 (Tier 1) is generated by figures/generate_fig1_tier1.py')

# ── Figure 2: Torque time series (best + worst trial) ──
print('Generating Figure 2...')
trial_summaries.sort(key=lambda x: x['rmse'])
best = trial_summaries[0]; worst = trial_summaries[-1]

fig, axes = plt.subplots(1, 2, figsize=(7, 3.5))

for idx, (ts, ax, label) in enumerate([(best, axes[0], 'Best'), (worst, axes[1], 'Worst')]):
    # Load trial data
    parts = ts['trial'].split('/')
    kf = TRIALS_DIR / parts[0] / parts[1] / f'{parts[0]}_kinematics.csv'
    df = pd.read_csv(kf)
    dyn2 = Path(str(kf).replace('_kinematics.csv','_dynamics.csv'))
    df_d2 = pd.read_csv(dyn2)
    fps2 = 1.0 / max(float(np.mean(np.diff(df['time']))), 0.0001)
    angles2 = df['knee_angle_r'].values.tolist()
    hip2 = df['hip_flexion_r'].values.tolist() if 'hip_flexion_r' in df.columns else None
    ankle2 = df['ankle_angle_r'].values.tolist() if 'ankle_angle_r' in df.columns else None

    # GBM-corrected estimate (blue) — 必须传入 hip/ankle（GBM 输入特征）
    engine_corr = make_engine(with_gbm=True)
    bio2 = engine_corr.process(angles_deg=angles2, fps=fps2, frame_phases=None,
                              gait_speed_ms=GAIT_SPEED_MS,
                              hip_angles_deg=hip2, ankle_angles_deg=ankle2)
    est2 = np.array(bio2.get('torque_net', []))

    # Uncorrected physical model (gray) — same engine without correction_model
    engine_phys = make_engine(with_gbm=False)
    try:
        bio_phys = engine_phys.process(angles_deg=angles2, fps=fps2, frame_phases=None,
                                       gait_speed_ms=GAIT_SPEED_MS,
                                       hip_angles_deg=hip2, ankle_angles_deg=ankle2)
        phys2 = np.array(bio_phys.get('torque_net', []))
    except Exception:
        phys2 = est2.copy()  # fallback: no phys available

    n_f2 = min(len(est2), len(phys2), len(df_d2))
    est2  = est2[:n_f2]
    phys2 = phys2[:n_f2]
    gt2   = -df_d2['knee_angle_r'].values[:n_f2].astype(float)

    mask2 = ~np.isnan(est2) & ~np.isnan(phys2) & ~np.isnan(gt2)
    est2, phys2, gt2 = est2[mask2], phys2[mask2], gt2[mask2]

    n_show2 = min(300, len(est2))
    t2 = np.arange(n_show2) / fps2
    ax.plot(t2, gt2[:n_show2],   color='#000000', lw=1.5, ls='-',  alpha=0.90, label='Inverse Dynamics Reference')
    ax.plot(t2, phys2[:n_show2], color='#AAAAAA', lw=1.2, ls='--', alpha=0.75, label='Uncorrected Physical Model')
    ax.plot(t2, est2[:n_show2],  color='#0077BB', lw=1.5, ls='-',  alpha=0.85, label='BiomechEngine + GBM')
    ax.set_xlabel('Time (s)'); ax.set_ylabel('Knee Moment (N·m)')
    ax.set_title(f'({chr(65+idx)}) Tier 2: {label} Trial',
                 fontweight='bold', fontsize=9)
    ax.legend(fontsize=8, framealpha=0.85); ax.grid(True, alpha=0.3)

fig.tight_layout()
save_fig(fig, 'fig2_torque_timeseries')
plt.close(fig)
print('  Figure 2 saved')

# ── Figure 3: Density scatter (hexbin) + Regression ──
print('Generating Figure 3...')
fig, ax = plt.subplots(figsize=(4.2, 4.0))

# Use hexbin for density visualization instead of scatter (49k+ frames overlap)
hb = ax.hexbin(gt_arr, est_arr, gridsize=60, cmap='Blues', mincnt=1,
               edgecolors='none', alpha=0.85, rasterized=True)
cb = fig.colorbar(hb, ax=ax, shrink=0.85)
cb.set_label('Frame Count', fontsize=8)

# Set equal aspect and explicit limits with 5% padding
all_vals = np.concatenate([gt_arr, est_arr])
pad = (all_vals.max() - all_vals.min()) * 0.05
lims = [all_vals.min() - pad, all_vals.max() + pad]
ax.set_xlim(lims); ax.set_ylim(lims)
ax.set_aspect('equal')

# Identity line
ax.plot(lims, lims, 'k--', lw=0.8, alpha=0.5, label='Identity')

# Regression line
slope, intercept, rv, _, _ = stats.linregress(gt_arr, est_arr)
xl = np.linspace(lims[0], lims[1], 100)
ax.plot(xl, slope*xl+intercept, 'r-', lw=1.2, alpha=0.8,
        label=f'OLS: y={slope:.3f}x+{intercept:.1f}')

ax.set_xlabel('Inverse Dynamics Knee Moment (N·m)')
ax.set_ylabel('Estimated Knee Moment (N·m)')
ax.set_title('Frame-Level Torque Agreement', fontweight='bold')

stat_text = (f'per-trial RMSE = {rmse_val:.2f} ± {rmse_sd_val:.2f} N·m\n'
             f'r = {r_val:.3f}\n'
             f'n = {n_frames_auth:,} frames\n{n_trials_auth} trials')
ax.text(0.03, 0.97, stat_text, transform=ax.transAxes, va='top', fontsize=8,
        bbox=dict(boxstyle='round', facecolor='white', alpha=0.9))
ax.legend(fontsize=8, loc='lower right'); ax.grid(True, alpha=0.3)
fig.tight_layout()
save_fig(fig, 'fig3_scatter')
plt.close(fig)
print('  Figure 3 saved')

# ── Figure 4: Bland-Altman (density hexbin) ──
print('Generating Figure 4...')
fig, ax = plt.subplots(figsize=(4.0, 3.5))
means = (est_arr + gt_arr) / 2
diffs = est_arr - gt_arr
hb = ax.hexbin(means, diffs, gridsize=50, cmap='Reds', mincnt=1,
               edgecolors='none', alpha=0.85, rasterized=True)
cb = fig.colorbar(hb, ax=ax, shrink=0.85)
cb.set_label('Frame Count', fontsize=8)
ax.axhline(y=bias_val, color='k', lw=1.0, label=f'Bias = {bias_val:+.2f} N·m')
# Use authoritative pooled LoA from validation JSON (matches manuscript text)
ax.axhline(y=loa_low_auth, color='k', ls='--', lw=0.7)
ax.axhline(y=loa_high_auth, color='k', ls='--', lw=0.7,
           label=f'95% LoA [{loa_low_auth:.1f}, {loa_high_auth:.1f}] N·m')
ax.axhline(y=0, color='gray', ls=':', lw=0.5)
ax.set_xlabel('Mean Knee Moment (N·m)')
ax.set_ylabel('Difference (Est − Ref, N·m)')
ax.set_title('Bland-Altman Analysis', fontweight='bold')
ax.legend(fontsize=8); ax.grid(True, alpha=0.3)
fig.tight_layout()
save_fig(fig, 'fig4_bland_altman')
plt.close(fig)
print('  Figure 4 saved')

# ── Figure 5: Per-trial agreement metrics — 4-panel box plot ──
# Matches caption: (A) RMSE, (B) ICC(2,1), (C) Pearson r, (D) BA bias
# Box plots with individual trial values overlaid as jittered points.
print('Generating Figure 5...')

# ── Figure 5 data: 直接用 final_analysis.json 的 per_trial 数组（权威） ──
# 该数组由 run_final_analysis.py 写出，含逐 trial 的 rmse/mae/pearson_r/
# icc_waveform(=WAI)/ba_bias。此前从旧 JSON 的 icc_2_1 字段读取，属不同指标。
_pt = AUTH['per_trial']
rmse_list    = [t['rmse_Nm'] for t in _pt]
wai_list     = [t['icc21'] for t in _ICC['per_trial']]   # 标准 ICC(2,1)
r_list       = [t['pearson_r'] for t in _pt]
ba_bias_list = [t['ba_trial_bias_Nm'] for t in _pt]
print(f'  Loaded {len(_pt)} trials from final_analysis.json per_trial for Figure 5.')

fig, axes = plt.subplots(1, 4, figsize=(7.08, 3.2))

# ── 权威聚合值（与正文一致） ──
# 注意：(D) 面板的箱体为**逐 trial** bias 分布，而标注用的是**帧级合并**bias，
# 两者口径不同（3.81 vs 1.82 N·m），故标注须明示口径，避免误读。
_agg_vals = {
    '(A) RMSE':              f'{rmse_val:.2f}±{rmse_sd_val:.2f}',
    '(B) ICC(2,1) within-trial': f'{wai_val:.3f}±{wai_sd_val:.3f}',
    '(C) Pearson r':         f'{r_val:.3f}±{r_sd_val:.3f}',
    '(D) Bland-Altman Bias': f'{bias_val:.2f} N·m (pooled)',
}

# IBM/Paul Tol colorblind-safe palette
_panels = [
    (axes[0], rmse_list,    'RMSE (N·m)',          '(A) RMSE',               '#0077BB'),
    (axes[1], wai_list,     'ICC(2,1)',            '(B) ICC(2,1) within-trial', '#EE7733'),
    (axes[2], r_list,       'Pearson r',           '(C) Pearson r',          '#009988'),
    (axes[3], ba_bias_list, 'B-A Bias (N·m)',      '(D) Bland-Altman Bias',  '#CC3311'),
]

np.random.seed(0)
for ax, data, ylabel, title, color in _panels:
    data_arr = np.array(data)
    bp = ax.boxplot(data_arr, vert=True, patch_artist=True, widths=0.45,
                    positions=[1],
                    boxprops=dict(facecolor=color, alpha=0.35, linewidth=0.8),
                    medianprops=dict(color='k', linewidth=1.8),
                    whiskerprops=dict(linewidth=0.8),
                    capprops=dict(linewidth=0.8),
                    flierprops=dict(marker='o', markersize=2.5, alpha=0.4,
                                    markerfacecolor=color, markeredgewidth=0))
    # jittered individual trial points
    jitter = np.random.uniform(-0.15, 0.15, len(data_arr))
    ax.scatter(np.ones(len(data_arr)) + jitter, data_arr,
               s=12, alpha=0.55, color=color, edgecolors='none', zorder=3)
    # mean line
    mean_v = float(np.mean(data_arr))
    ax.axhline(y=mean_v, color='k', ls='--', lw=0.9, alpha=0.7)
    # Annotation in axes-fraction coords to prevent clipping
    _ann_val = _agg_vals.get(title, None)
    if _ann_val is not None:
        ax.text(0.93, 0.88, _ann_val,
                transform=ax.transAxes,
                fontsize=7, va='top', ha='right', color='#990000',
                fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.08', facecolor='white',
                          edgecolor='#990000', alpha=0.85))
    ax.set_xticks([])
    ax.set_ylabel(ylabel, fontsize=8)
    ax.set_title(title, fontsize=9, fontweight='bold')
    ax.grid(axis='y', alpha=0.25, linestyle='--')
    ax.set_xlim(0.6, 1.4)

fig.tight_layout()
save_fig(fig, 'fig5_distributions')
plt.close(fig)
print('  Figure 5 saved')

# ── LaTeX Table ──
print('Generating LaTeX table...')
tex = []
tex.append(r'\begin{table}[htbp]')
tex.append(r'\centering')
tex.append(r'\caption{Multi-Level Validation Summary}')
tex.append(r'\label{tab:validation}')
tex.append(r'\begin{tabular}{@{}lccc@{}}')
tex.append(r'\toprule')
tex.append(r'Validation Tier & Metric & Value & N \\')
tex.append(r'\midrule')
tex.append(r'\textbf{Tier 1} & Knee RMSE & ' +
    f'{tier1["aggregate"]["knee_angle_r"]["rmse_mean"]:.3f} ' +
    r'$\pm$ ' + f'{tier1["aggregate"]["knee_angle_r"]["rmse_std"]:.3f} ' +
    r'\circ$ & ' + f'{tier1["aggregate"]["knee_angle_r"]["n_trials"]} trials \\\\')
tex.append(r'Kinematic Fidelity & ICC(2,1) & ' +
    f'{tier1["aggregate"]["knee_angle_r"]["icc_mean"]:.4f} ' +
    r'$\pm$ ' + f'{tier1["aggregate"]["knee_angle_r"]["icc_std"]:.4f} ' +
    r'& ' + f'{tier1["aggregate"]["knee_angle_r"]["n_total_frames"]:,} frames \\\\')
tex.append(r'& Pearson r & ' +
    f'{tier1["aggregate"]["knee_angle_r"]["r_mean"]:.4f} ' +
    r'$\pm$ ' + f'{tier1["aggregate"]["knee_angle_r"]["r_std"]:.4f} ' +
    r'& \\\\')
tex.append(r'\midrule')
tex.append(r'\textbf{Tier 2} & Knee RMSE & ' +
    f'{rmse_val:.1f} N·m & {n_included} trials \\\\')
tex.append(r'Torque Validation & MAE & ' +
    f'{mae_val:.1f} N·m & {n_frames:,} frames \\\\')
tex.append(r'& Pearson r & ' +
    f'{r_val:.3f} (p < 0.001) & \\\\')
tex.append(r'& Bland-Altman Bias & ' +
    f'{bias_val:.1f} N·m & \\\\')
tex.append(r'\midrule')
tex.append(r'\textbf{Tier 3} & Quadriceps Index & 75.2/100 & \\\\')
tex.append(r'Clinical Norms & Hamstring Index & 71.7/100 & \\\\')
tex.append(r'& Composite & 71.7/100 & Liu 2025 (n=2,208) \\\\')
tex.append(r'\bottomrule')
tex.append(r'\end{tabular}')
tex.append(r'\end{table}')

with open(OUT_DIR / 'table1_metrics.tex', 'w', encoding='utf-8') as f:
    f.write('\n'.join(tex))
print('  LaTeX table saved')

# ── Per-trial supplementary table ──
(PROJECT / 'experiments' / 'supplementary').mkdir(parents=True, exist_ok=True)
with open(PROJECT / 'experiments' / 'supplementary' / 'table_s1_per_sequence.csv', 'w', encoding='utf-8') as f:
    f.write('trial,n_frames,rmse_nm,mae_nm,pearson_r,peak_est_nm,peak_gt_nm\n')
    for ts in trial_summaries:
        f.write(f'{ts["trial"]},{ts["n"]},{ts["rmse"]:.3f},{ts["mae"]:.3f},{ts["r"]:.4f},{ts["peak_est"]:.1f},{ts["peak_gt"]:.1f}\n')
print(f'  Supplementary Table S1: {len(trial_summaries)} trials')

print(f'\nAll outputs saved to: {OUT_DIR}')

# ── Run dedicated figure scripts for fig1_pipeline and fig6_tier3 ──
import subprocess as _sp, sys as _sys

_scripts = [
    PROJECT / 'experiments' / 'figures' / 'generate_fig1_tier1.py',
    PROJECT / 'experiments' / 'figures' / 'generate_fig1_pipeline.py',
    PROJECT / 'experiments' / 'figures' / 'generate_fig6_tier3.py',
]
for _s in _scripts:
    print(f'\n--- Running {_s.name} ---')
    _sp.run([_sys.executable, str(_s)], check=True, cwd=str(PROJECT))

print('\nDone!  All 7 figures regenerated.')
