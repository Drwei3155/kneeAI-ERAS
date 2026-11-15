#!/usr/bin/env python3
"""诊断 GBM 校正模型是否生效（含真实AB06数据测试）。"""
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.biomech_engine import BiomechEngine, BodySegmentParams

# ── 1. 检查模型本身 ──
d = pickle.load(open("core/models/gbm_correction.pkl", "rb"))
model = d["model"]
print(f"Model type: {type(model).__name__}")
print(f"Feature names: {d.get('feature_names')}")
print(f"Training r: {d.get('training_r', 'N/A'):.4f}")
print(f"Training RMSE: {d.get('training_rmse', 'N/A')} N·m")

# 用随机步行数据做预测
np.random.seed(42)
n = 100
angle = np.linspace(10, 60, n) + np.random.randn(n) * 2
omega = np.gradient(angle, 0.01)
alpha = np.gradient(omega, 0.01)
feat = np.column_stack([
    angle, np.sin(np.radians(angle)), np.cos(np.radians(angle)),
    omega, np.abs(omega), omega * np.sign(angle + 1e-6),
    alpha,
    np.ones(n) * 30,
    np.ones(n) * 10,
    angle * omega * 0.01,
    np.random.randn(n) * 30 + 20,
    (np.ones(n) * 800 + np.random.randn(n) * 50) * 0.01,
    np.sign(omega + 1e-6),
    np.sin(2 * np.radians(angle)),
    omega / (1.0 + np.abs(angle) / 30),
])
pred = model.predict(feat)
print(f"\n▶ GBM predictions on synthetic data:")
print(f"   min={pred.min():.2f}, max={pred.max():.2f}")
print(f"   mean={pred.mean():.2f}, std={pred.std():.2f}")

# ── 2. 对比引擎输出（合成数据） ──
patient = {"weight": 72.0, "height": 175.0, "age": 28,
           "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他"}
seg = BodySegmentParams(patient)
engine_with = BiomechEngine(seg, position="站立", correction_model="core/models/gbm_correction.pkl")
engine_without = BiomechEngine(seg, position="站立")

angles_deg = (np.sin(np.linspace(0, 4 * np.pi, 200)) * 30 + 30 + np.random.randn(200) * 1.0)
hip = np.ones(200) * 30
ankle = np.ones(200) * 10

r1 = engine_with.process(angles_deg=angles_deg.tolist(), fps=50, gait_speed_ms=1.2,
                          hip_angles_deg=hip.tolist(), ankle_angles_deg=ankle.tolist())
r2 = engine_without.process(angles_deg=angles_deg.tolist(), fps=50, gait_speed_ms=1.2,
                             hip_angles_deg=hip.tolist(), ankle_angles_deg=ankle.tolist())
tw = np.array(r1["torque_net"])
two = np.array(r2["torque_net"])
diff = tw - two
print(f"\n▶ Synthetic data engine comparison:")
print(f"   With correction:    mean={tw.mean():.2f}, std={tw.std():.2f}")
print(f"   Without correction: mean={two.mean():.2f}, std={two.std():.2f}")
print(f"   Identical output?   {np.allclose(tw, two, atol=1e-10)}")

# ── 3. 用真实AB06 trial对比 ──
trial_dir = Path("experiments/results/run_addbiomech/ab06_trials/AB06_split1/trial_1")
kin_file = sorted(trial_dir.glob("*kinematics*.csv"))
dyn_file = sorted(trial_dir.glob("*dynamics*.csv"))
if kin_file and dyn_file:
    dfk = pd.read_csv(kin_file[0])
    dfd = pd.read_csv(dyn_file[0])
    t = dfk["time"].values
    fps = 1.0 / max(np.mean(np.diff(t)), 0.0001)
    angle = dfk["knee_angle_r"].values
    torque_gt = -dfd["knee_angle_r"].values
    hip = dfk.get("hip_flexion_r", pd.Series(np.zeros(len(dfk)))).values
    ankle = dfk.get("ankle_angle_r", pd.Series(np.zeros(len(dfk)))).values

    seg3 = BodySegmentParams({"weight": 74.8, "height": 180.0, "age": 28,
                              "gender": "男", "weeks_post_op": 52.0, "surgery_type": "其他"})
    ew3 = BiomechEngine(seg3, position="站立", correction_model="core/models/gbm_correction.pkl")
    ewo3 = BiomechEngine(seg3, position="站立")

    rw3 = ew3.process(angles_deg=angle.tolist(), fps=fps, gait_speed_ms=1.2,
                       hip_angles_deg=hip.tolist(), ankle_angles_deg=ankle.tolist())
    rwo3 = ewo3.process(angles_deg=angle.tolist(), fps=fps, gait_speed_ms=1.2,
                        hip_angles_deg=hip.tolist(), ankle_angles_deg=ankle.tolist())

    tw3 = np.array(rw3["torque_net"])
    two3 = np.array(rwo3["torque_net"])
    diff3 = tw3 - two3
    print(f"\n▶ REAL AB06 trial_1:")
    print(f"   With correction torque:    mean={tw3.mean():.2f}, std={tw3.std():.2f}")
    print(f"   Without correction torque: mean={two3.mean():.2f}, std={two3.std():.2f}")
    print(f"   GT torque:                 mean={torque_gt.mean():.2f}, std={torque_gt.std():.2f}")
    print(f"   Correction applied?        {not np.allclose(tw3, two3, atol=1e-10)}")
    print(f"   Correction Δ mean:         {diff3.mean():.2f}, max_abs: {np.max(np.abs(diff3)):.2f}")

    # RMSE对比
    min_len = min(len(tw3), len(two3), len(torque_gt))
    rmse_corr = float(np.sqrt(np.mean((tw3[:min_len] - torque_gt[:min_len])**2)))
    rmse_raw = float(np.sqrt(np.mean((two3[:min_len] - torque_gt[:min_len])**2)))
    print(f"\n▶ RMSE comparison on real trial:")
    print(f"   With correction:    {rmse_corr:.2f} N·m")
    print(f"   Without correction: {rmse_raw:.2f} N·m")
    print(f"   Improvement:        {rmse_raw - rmse_corr:.2f} N·m ({(1-rmse_corr/rmse_raw)*100:.1f}%)")
