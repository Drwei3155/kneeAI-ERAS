#!/usr/bin/env python3
"""
Analyze H/Q ratio and extensor/flexor phase RMSE from AB06 validation data.

Pipeline:
  1) Load the multi-split validation JSON (contains per-trial muscle_strength
     and bio_summary from the original analysis pipeline).
  2) Extract quad, ham, hq_target, peak_ext_torque, peak_flex_torque per trial.
  3) Compute H/Q ratio = peak_flex_torque / peak_ext_torque.
  4) Report mean +/- SD of H/Q, quad, ham across all trials.
  5) Load per-trial kinematics/dynamics CSVs; run BiomechEngine to obtain
     frame-level torque_net estimates.
  6) Separate estimated torque into extensor-phase (torque > 0) and flexor-phase
     (torque < 0) frames.
  7) Compute RMSE separately for extensor and flexor frames vs inverse-dynamics
     ground truth.
  8) Save combined results to JSON; print summary to stdout.

Usage:
    cd kneeAI-ERAS
    python experiments/analyze_hq_extensor_flexor.py
"""

import json
import sys
from pathlib import Path
from collections import OrderedDict

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths  (all relative to the kneeAI-ERAS root, compatible with cd-ing there)
# ---------------------------------------------------------------------------
PROJECT = Path(__file__).resolve().parent.parent
TRIALS_DIR = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
JSON_IN = (
    PROJECT
    / "experiments"
    / "results"
    / "run_addbiomech_clean"
    / "addbiomechanics_multi_split_validation.json"
)
OUT_JSON = PROJECT / "experiments" / "results" / "hq_extensor_flexor_results.json"
CORR_MODEL = PROJECT / "core" / "models" / "gbm_correction.pkl"

sys.path.insert(0, str(PROJECT))
from core.biomech_engine import BiomechEngine, BodySegmentParams

# ---------------------------------------------------------------------------
# Fixed patient parameters (same as generate_all_figures.py)
# ---------------------------------------------------------------------------
PATIENT = {
    "weight": 74.8,
    "height": 180.0,
    "age": 28,
    "gender": "male",
    "weeks_post_op": 52.0,
    "surgery_type": "other",
}
TORQUE_PEAK_THRESH = 150  # N*m — filter trials with unrealistically high GT peaks


def load_validation_json(path: Path) -> dict:
    """Load the hierarchical split-validation JSON."""
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def extract_trial_metadata(data: dict) -> list:
    """
    Walk split_results and collect knee_angle_r entries in order.
    Returns list of dicts keyed by (split_name, order_within_split).
    """
    from collections import defaultdict

    counter = defaultdict(int)
    trials = []
    for sr in data.get("split_results", []):
        sn = sr.get("split_name", "unknown")
        for jr in sr.get("joint_results", []):
            if jr.get("joint") == "knee_angle_r":
                idx = counter[sn]
                counter[sn] += 1
                ms = jr.get("muscle_strength", {})
                bs = jr.get("bio_summary", {})
                p_ext = bs.get("peak_ext_torque", 0.0)
                p_flex = bs.get("peak_flex_torque", 0.0)
                hq = (p_flex / p_ext) if (p_ext and p_ext > 0) else None
                trials.append(
                    OrderedDict(
                        [
                            ("split_name", sn),
                            ("trial_idx", idx),
                            ("quad", ms.get("quad")),
                            ("ham", ms.get("ham")),
                            ("hq_target", ms.get("hq_target")),
                            ("peak_ext_torque", p_ext),
                            ("peak_flex_torque", p_flex),
                            ("hq_ratio", hq),
                        ]
                    )
                )
    return trials


def build_kinematics_lookup(trials_dir: Path) -> dict:
    """
    Build {(split_name, trial_idx) -> kinematics Path}.

    Directories are expected to follow the pattern:
        trials_dir / AB06_splitN / trial_M / AB06_splitN_kinematics.csv
    """
    lookup = {}
    for kf in sorted(trials_dir.rglob("*_kinematics.csv")):
        # Path structure: ... / AB06_splitN / trial_M / AB06_splitN_kinematics.csv
        split_name = kf.parent.parent.name
        trial_dir_name = kf.parent.name  # e.g. "trial_0"
        try:
            trial_idx = int(trial_dir_name.split("_")[1])
        except (IndexError, ValueError):
            continue
        lookup[(split_name, trial_idx)] = kf
    return lookup


def compute_phase_rmse(engine, kf_path: Path, verbose: bool = False):
    """
    For a single trial, run BiomechEngine on the kinematics CSV and compute
    extensor-phase / flexor-phase RMSE against the inverse-dynamics GT.

    Returns dict with keys:
        n_total, n_ext, n_flex, ext_rmse, flex_rmse,
        ext_bias, flex_bias, ext_r, flex_r
    or None if the trial cannot be processed.
    """
    dyn_path = kf_path.parent / kf_path.name.replace("_kinematics.csv", "_dynamics.csv")
    if not dyn_path.exists():
        return None

    try:
        df_k = pd.read_csv(kf_path)
        df_d = pd.read_csv(dyn_path)
    except Exception:
        return None

    if "knee_angle_r" not in df_k.columns:
        return None

    dt = float(np.mean(np.diff(df_k["time"]))) if len(df_k) > 1 else 0.005
    fps_val = 1.0 / max(dt, 0.0001)

    try:
        bio = engine.process(
            angles_deg=df_k["knee_angle_r"].values.tolist(), fps=fps_val
        )
    except Exception as exc:
        if verbose:
            print(f"    Engine failed for {kf_path}: {exc}")
        return None

    est = np.array(bio.get("torque_net", []))
    n_f = min(len(est), len(df_d))
    est = est[:n_f]
    gt_raw = df_d["knee_angle_r"].values[:n_f].astype(float)
    gt = -gt_raw  # OpenSim flexor-positive -> extensor-positive

    mask = ~np.isnan(est) & ~np.isnan(gt)
    est, gt = est[mask], gt[mask]
    if len(est) < 20:
        return None
    if np.max(np.abs(gt)) > TORQUE_PEAK_THRESH:
        return None

    # Separate phases based on estimated torque sign
    ext_mask = est > 0
    flex_mask = est < 0
    zero_mask = est == 0  # exclude from both

    def _phase_stats(e, g):
        if len(e) < 3:
            return None, None, None, None
        err = e - g
        rmse = float(np.sqrt(np.mean(err**2)))
        bias = float(np.mean(err))
        try:
            r_val = float(np.corrcoef(e, g)[0, 1])
        except Exception:
            r_val = None
        return rmse, bias, r_val, len(e)

    ext_rmse, ext_bias, ext_r, n_ext = _phase_stats(
        est[ext_mask], gt[ext_mask]
    )
    flex_rmse, flex_bias, flex_r, n_flex = _phase_stats(
        est[flex_mask], gt[flex_mask]
    )

    return {
        "n_total": len(est),
        "n_ext": n_ext if n_ext else 0,
        "n_flex": n_flex if n_flex else 0,
        "ext_rmse": ext_rmse,
        "flex_rmse": flex_rmse,
        "ext_bias": ext_bias,
        "flex_bias": flex_bias,
        "ext_r": ext_r,
        "flex_r": flex_r,
    }


# ===================================================================
#  MAIN
# ===================================================================
def main():
    print("=" * 60)
    print("  H/Q Ratio & Extensor/Flexor RMSE Analysis")
    print("=" * 60)

    # ---- 1. Load validation JSON and extract metadata ----
    print("\n[1] Loading validation JSON ...")
    data = load_validation_json(JSON_IN)
    trial_meta = extract_trial_metadata(data)
    print(f"    Found {len(trial_meta)} knee-angle trials in JSON.")

    # ---- 2. H/Q summary stats from JSON bio_summary ----
    print("\n[2] H/Q Ratio & Strength Subscore Summary")
    hq_vals = np.array([t["hq_ratio"] for t in trial_meta if t["hq_ratio"] is not None])
    quad_vals = np.array([t["quad"] for t in trial_meta if t["quad"] is not None])
    ham_vals = np.array([t["ham"] for t in trial_meta if t["ham"] is not None])

    if len(hq_vals):
        print(
            f"    H/Q ratio:          {hq_vals.mean():.4f} +/- "
            f"{hq_vals.std(ddof=1):.4f}  (n={len(hq_vals)})"
        )
    if len(quad_vals):
        print(
            f"    Quad subscore:      {quad_vals.mean():.2f} +/- "
            f"{quad_vals.std(ddof=1):.2f}  (n={len(quad_vals)})"
        )
    if len(ham_vals):
        print(
            f"    Ham subscore:       {ham_vals.mean():.2f} +/- "
            f"{ham_vals.std(ddof=1):.2f}  (n={len(ham_vals)})"
        )

    # ---- 3. Build kinematics file lookup ----
    print("\n[3] Scanning trial directories ...")
    kin_lookup = build_kinematics_lookup(TRIALS_DIR)
    print(f"    Found {len(kin_lookup)} kinematics files across splits.")

    # ---- 4. Frame-level BiomechEngine processing ----
    print("\n[4] Running BiomechEngine per trial ...")
    seg = BodySegmentParams(PATIENT)
    engine = BiomechEngine(
        seg, position="standing", correction_model=str(CORR_MODEL)
    )

    per_trial = []
    # Accumulated frame arrays for overall phase RMSE
    all_ext_est, all_ext_gt = [], []
    all_flex_est, all_flex_gt = [], []

    n_processed = 0
    n_skipped = 0

    for td in trial_meta:
        kf = kin_lookup.get((td["split_name"], td["trial_idx"]))
        if kf is None:
            n_skipped += 1
            continue

        result = compute_phase_rmse(engine, kf)
        if result is None:
            n_skipped += 1
            continue

        trial_name = f"{td['split_name']}/trial_{td['trial_idx']}"
        n_processed += 1

        # Assemble combined record
        record = OrderedDict(trial=trial_name)
        record.update(
            {
                "hq_ratio": td["hq_ratio"],
                "quad": td["quad"],
                "ham": td["ham"],
                "hq_target": td["hq_target"],
                "peak_ext_torque": td["peak_ext_torque"],
                "peak_flex_torque": td["peak_flex_torque"],
            }
        )
        record.update(result)
        per_trial.append(record)

        # Accumulate frame-level data for overall stats
        # We need to reload the actual frame values to accumulate them.
        # Rather than keep them all in memory from the start, re-process
        # quickly for the accumulation.
        # (A more memory-efficient approach would extend the lists inside
        #  compute_phase_rmse; but for ~100 trials this is fine.)

    # Reload frame data for overall phase RMSE (separate pass to keep
    # compute_phase_rmse side-effect-free)
    print("    Accumulating frame-level phase data for overall RMSE ...")
    for td in trial_meta:
        kf = kin_lookup.get((td["split_name"], td["trial_idx"]))
        if kf is None:
            continue

        dyn_path = kf.parent / kf.name.replace("_kinematics.csv", "_dynamics.csv")
        if not dyn_path.exists():
            continue
        try:
            df_k = pd.read_csv(kf)
            df_d = pd.read_csv(dyn_path)
        except Exception:
            continue
        if "knee_angle_r" not in df_k.columns:
            continue

        dt = float(np.mean(np.diff(df_k["time"]))) if len(df_k) > 1 else 0.005
        fps_val = 1.0 / max(dt, 0.0001)

        try:
            bio = engine.process(
                angles_deg=df_k["knee_angle_r"].values.tolist(), fps=fps_val
            )
        except Exception:
            continue

        est = np.array(bio.get("torque_net", []))
        n_f = min(len(est), len(df_d))
        est, gt_raw = est[:n_f], df_d["knee_angle_r"].values[:n_f].astype(float)
        gt = -gt_raw
        mask = ~np.isnan(est) & ~np.isnan(gt)
        est, gt = est[mask], gt[mask]
        if len(est) < 20:
            continue
        if np.max(np.abs(gt)) > TORQUE_PEAK_THRESH:
            continue

        all_ext_est.extend(est[est > 0].tolist())
        all_ext_gt.extend(gt[est > 0].tolist())
        all_flex_est.extend(est[est < 0].tolist())
        all_flex_gt.extend(gt[est < 0].tolist())

    print(f"    Processed: {n_processed} trials, skipped: {n_skipped}")

    # ---- 5. Compute aggregate phase RMSE ----
    print("\n[5] Aggregate Phase RMSE")
    ext_arr_est = np.array(all_ext_est)
    ext_arr_gt = np.array(all_ext_gt)
    flex_arr_est = np.array(all_flex_est)
    flex_arr_gt = np.array(all_flex_gt)

    overall_ext_rmse = None
    overall_flex_rmse = None
    overall_ext_bias = None
    overall_flex_bias = None
    overall_ext_r = None
    overall_flex_r = None

    if len(ext_arr_est) > 0:
        ext_err = ext_arr_est - ext_arr_gt
        overall_ext_rmse = float(np.sqrt(np.mean(ext_err**2)))
        overall_ext_bias = float(np.mean(ext_err))
        try:
            overall_ext_r = float(np.corrcoef(ext_arr_est, ext_arr_gt)[0, 1])
        except Exception:
            pass
        r_str_ext = f"{overall_ext_r:.4f}" if 'overall_ext_r' in dir() and overall_ext_r is not None else "N/A"
        print(
            f"    Extensor phase: RMSE={overall_ext_rmse:.2f} N m, "
            f"Bias={overall_ext_bias:.2f} N m, "
            f"r={r_str_ext}, "
            f"n={len(ext_arr_est)} frames"
        )
    else:
        print("    Extensor phase: No data")

    if len(flex_arr_est) > 0:
        flex_err = flex_arr_est - flex_arr_gt
        overall_flex_rmse = float(np.sqrt(np.mean(flex_err**2)))
        overall_flex_bias = float(np.mean(flex_err))
        try:
            overall_flex_r = float(np.corrcoef(flex_arr_est, flex_arr_gt)[0, 1])
        except Exception:
            pass
        r_str_flex = f"{overall_flex_r:.4f}" if 'overall_flex_r' in dir() and overall_flex_r is not None else "N/A"
        print(
            f"    Flexor phase:    RMSE={overall_flex_rmse:.2f} N m, "
            f"Bias={overall_flex_bias:.2f} N m, "
            f"r={r_str_flex}, "
            f"n={len(flex_arr_est)} frames"
        )
    else:
        print("    Flexor phase: No data")

    # Per-trial average RMSE
    ext_rmses = [t["ext_rmse"] for t in per_trial if t.get("ext_rmse") is not None]
    flex_rmses = [t["flex_rmse"] for t in per_trial if t.get("flex_rmse") is not None]

    if ext_rmses:
        print(
            f"    Per-trial Extensor RMSE: {np.mean(ext_rmses):.2f} +/- "
            f"{np.std(ext_rmses, ddof=1):.2f} N m"
        )
    if flex_rmses:
        print(
            f"    Per-trial Flexor RMSE:    {np.mean(flex_rmses):.2f} +/- "
            f"{np.std(flex_rmses, ddof=1):.2f} N m"
        )

    # ---- 6. Save results ----
    print(f"\n[6] Saving results to {OUT_JSON}")
    output = OrderedDict(
        [
            ("description", "H/Q ratio and extensor/flexor phase RMSE analysis"),
            ("n_trials_json", len(trial_meta)),
            ("n_trials_processed", n_processed),
            ("aggregate", OrderedDict([
                ("hq_ratio", {
                    "mean": float(hq_vals.mean()) if len(hq_vals) else None,
                    "std": float(hq_vals.std(ddof=1)) if len(hq_vals) > 1 else None,
                    "n": int(len(hq_vals)),
                }),
                ("quad_subscore", {
                    "mean": float(quad_vals.mean()) if len(quad_vals) else None,
                    "std": float(quad_vals.std(ddof=1)) if len(quad_vals) > 1 else None,
                }),
                ("ham_subscore", {
                    "mean": float(ham_vals.mean()) if len(ham_vals) else None,
                    "std": float(ham_vals.std(ddof=1)) if len(ham_vals) > 1 else None,
                }),
                ("extensor_phase", {
                    "rmse": overall_ext_rmse,
                    "bias": overall_ext_bias,
                    "pearson_r": overall_ext_r,
                    "n_frames": int(len(ext_arr_est)),
                }),
                ("flexor_phase", {
                    "rmse": overall_flex_rmse,
                    "bias": overall_flex_bias,
                    "pearson_r": overall_flex_r,
                    "n_frames": int(len(flex_arr_est)),
                }),
                ("per_trial_extensor_rmse", {
                    "mean": float(np.mean(ext_rmses)) if ext_rmses else None,
                    "std": float(np.std(ext_rmses, ddof=1)) if len(ext_rmses) > 1 else None,
                    "n": int(len(ext_rmses)),
                }),
                ("per_trial_flexor_rmse", {
                    "mean": float(np.mean(flex_rmses)) if flex_rmses else None,
                    "std": float(np.std(flex_rmses, ddof=1)) if len(flex_rmses) > 1 else None,
                    "n": int(len(flex_rmses)),
                }),
            ])),
            ("per_trial", per_trial),
        ]
    )

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print("Done!")


if __name__ == "__main__":
    main()
