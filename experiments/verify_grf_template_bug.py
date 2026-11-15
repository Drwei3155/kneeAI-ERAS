#!/usr/bin/env python3
"""
verify_grf_template_bug.py — 核验 GRF 模板实现 (两份审稿意见共同指出的核心问题)
================================================================================
待核验的三项主张
----------------------------------------------------------------------------
  A. 论文 §2.2 称模板为 "fixed biphasic waveform with shape_k = 2.5";
     但 process() 传 frame_phases=None, 故 estimate_vertical_grf_v2() 三级
     回退全部落空, 实际执行 _estimate_simplified()。
     -> 需确认实际调用的分支

  B. _estimate_simplified() 使用 cycle_pos = (i % 100) / 100, 周期恒为 100 帧。
     -> 若采样率为 200 Hz, 周期 = 0.5 s = 2 Hz, 与步态周期无关;
        若改变 fps 而周期不变, 则确认周期由**采样率**而非步态决定

  C. 波形为 body_weight_N * (0.7 + 0.4*sin(2*pi*cycle_pos)) * peak1_ratio,
     取值范围 0.3*1.05 ~ 1.1*1.05 BW (peak1_ratio=1.05),
     **从不归零** —— 即摆动相也施加了载荷

  D. 后果: M_grf 项带巨大正偏, 使未校正峰值达到 1.9 N.m/kg,
     远超文献上限 (Winter 2009: 步行膝力矩约 0.4-0.6 N.m/kg)

输出: experiments/results/grf_template_bug_check.json
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

PROJECT = Path(__file__).resolve().parent.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from core.biomech_engine import BiomechEngine, BodySegmentParams, GRAVITY  # noqa: E402

RESULTS = PROJECT / "experiments" / "results"
OUT = RESULTS / "grf_template_bug_check.json"
TRIALS = RESULTS / "run_addbiomech" / "ab06_trials" / "AB06_split0"

P_AB06 = {"weight": 74.8, "height": 180.0, "age": 28, "gender": "男",
          "weeks_post_op": 52.0, "surgery_type": "其他"}


def log(m=""):
    print(m, flush=True)


def load_one_trial():
    for td in sorted(x for x in TRIALS.glob("trial_*") if x.is_dir()):
        kin = sorted(td.glob("*kinematics*.csv"))
        dyn = sorted(td.glob("*dynamics*.csv"))
        if kin and dyn:
            return td, kin[0], dyn[0]
    return None, None, None


def main():
    log("=" * 86)
    log("GRF 模板实现核验")
    log("=" * 86)

    td, kin, dyn = load_one_trial()
    if not kin:
        log("  !! 找不到 trial")
        return
    log(f"\n使用 trial: {td.name}")

    dk = pd.read_csv(kin); dd = pd.read_csv(dyn)
    angle = dk["knee_angle_r"].values.astype(float)
    gt = -dd["knee_angle_r"].values.astype(float)
    dt = float(np.mean(np.diff(dk["time"])))
    fps = 1.0 / dt
    log(f"  帧数 {len(dk)}, dt={dt*1000:.2f} ms, fps={fps:.1f}")

    out = {"trial": str(td.name), "fps": fps, "n_frames": len(dk)}

    # ── A/B/C: 直接检查引擎产出的 grf_vertical ──
    seg = BodySegmentParams(P_AB06)
    eng = BiomechEngine(seg, position="站立")
    bio = eng.process(angles_deg=angle.tolist(), fps=fps, frame_phases=None,
                      gait_speed_ms=1.2,
                      hip_angles_deg=dk["hip_flexion_r"].values.tolist(),
                      ankle_angles_deg=dk["ankle_angle_r"].values.tolist())
    grf = np.array(bio["grf_vertical"], dtype=float)
    bw = seg.bw * GRAVITY

    log(f"\n[A] 实际调用的 GRF 分支")
    log(f"    grf_method = {bio.get('grf_method')}")
    log(f"    body_weight_N = {bw:.1f} N")
    out["grf_method"] = bio.get("grf_method")
    out["body_weight_N"] = bw

    log(f"\n[B] 波形周期 (Fourier 主频)")
    x = grf - grf.mean()
    if np.std(x) > 0:
        freqs = np.fft.rfftfreq(len(x), d=dt)
        spec = np.abs(np.fft.rfft(x))
        spec[0] = 0
        f_peak = float(freqs[np.argmax(spec)])
        T = 1.0 / f_peak if f_peak > 0 else float("inf")
    else:
        f_peak, T = 0.0, float("inf")
    log(f"    主频 = {f_peak:.4f} Hz  ->  周期 = {T*1000:.1f} ms = {T/dt:.1f} 帧")
    log(f"    预期 (若走 _estimate_simplified): 100 帧 = {100*dt*1000:.1f} ms = {1/(100*dt):.3f} Hz")
    out["dominant_freq_Hz"] = f_peak
    out["period_ms"] = T * 1000
    out["period_frames"] = T / dt
    out["expected_frames_if_simplified"] = 100

    log(f"\n[C] 取值范围 (是否归零 = 是否区分支撑/摆动相)")
    log(f"    GRF/BW: min={grf.min()/bw:.4f}  max={grf.max()/bw:.4f}  mean={grf.mean()/bw:.4f}")
    log(f"    理论 (simplified): 0.3*1.05={0.3*1.05:.4f} ~ 1.1*1.05={1.1*1.05:.4f} BW")
    frac_zero = float((grf < 0.05 * bw).mean())
    log(f"    低于 0.05 BW 的帧比例 = {100*frac_zero:.2f}%   (真实步态摆动相应约 40%)")
    out["grf_min_BW"] = float(grf.min() / bw)
    out["grf_max_BW"] = float(grf.max() / bw)
    out["frac_below_005BW"] = frac_zero

    # ── D: 周期是否由采样率决定 (改 fps 看周期是否变化) ──
    log(f"\n[D] 周期是否依赖采样率 (而非步态)")
    for f_test in (100.0, 200.0, 400.0):
        if abs(f_test - fps) < 1:
            continue
        try:
            b2 = eng.process(angles_deg=angle.tolist(), fps=f_test, frame_phases=None,
                             gait_speed_ms=1.2,
                             hip_angles_deg=dk["hip_flexion_r"].values.tolist(),
                             ankle_angles_deg=dk["ankle_angle_r"].values.tolist())
            g2 = np.array(b2["grf_vertical"], dtype=float)
            x2 = g2 - g2.mean()
            fr2 = np.fft.rfftfreq(len(x2), d=1.0 / f_test)
            sp2 = np.abs(np.fft.rfft(x2)); sp2[0] = 0
            fp2 = float(fr2[np.argmax(sp2)])
            log(f"    fps={f_test:6.1f} -> 主频 {fp2:.3f} Hz, 周期 {1/fp2*1000:6.1f} ms "
                f"= {1/fp2*f_test:.1f} 帧")
        except Exception as e:
            log(f"    fps={f_test:6.1f} -> 失败: {e}")

    # ── E: 该 GRF 项对合力的贡献 ──
    log(f"\n[E] 未校正模型峰值 vs 生理范围")
    m_net = np.array(bio["torque_net"], dtype=float)   # 无 GBM (未传 correction_model)
    pk = float(np.max(np.abs(m_net)))
    mass = P_AB06["weight"]
    log(f"    未校正峰值 = {pk:.1f} N.m = {pk/mass:.3f} N.m/kg")
    log(f"    文献步行膝力矩上限 (Winter 2009) 约 0.4-0.6 N.m/kg")
    log(f"    超出倍数 = {pk/mass/0.6:.2f}x (相对 0.6) / {pk/mass/0.4:.2f}x (相对 0.4)")
    out["uncorrected_peak_Nm"] = pk
    out["uncorrected_peak_Nm_per_kg"] = pk / mass

    log(f"\n[F] 参考 (逆动力学) 峰值")
    gt_peak = float(np.nanmax(np.abs(gt)))
    log(f"    GT 峰值 = {gt_peak:.1f} N.m = {gt_peak/mass:.3f} N.m/kg")
    out["gt_peak_Nm_per_kg"] = gt_peak / mass

    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    log(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
