# -*- coding: utf-8 -*-
"""make_calibration_output_stats.py — 生成标定后输出统计（用于正文的"标定≈常数"论证）"""
import json
from pathlib import Path

import numpy as np

PROJECT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
CACHE = PROJECT / "experiments" / "results" / "_engine_feature_cache.npz"
OUT = PROJECT / "experiments" / "results" / "calibration_output_stats.json"

z = np.load(CACHE, allow_pickle=True)
Mraw, GT, seg = z["Mraw_ev"], z["GT_ev"], z["seg_ev"]
keep = np.zeros(len(Mraw), dtype=bool)
off = 0
for n in seg:
    keep[off:off + n] = True
    off += n
m = keep & (GT != 0)
x, y = Mraw[m], GT[m]

ALPHA_SCALE = 0.09665481949625974          # Q1 仅尺度
A2, B2 = 0.05230039205323107, 3.1271135203845337   # Q1 两参数
CONST = float(y.mean())

def out_stats(e):
    return {"out_mean": float(e.mean()), "out_sd": float(e.std(ddof=1)),
            "rmse": float(np.sqrt(np.mean((e - y) ** 2))),
            "r": float(np.corrcoef(e, y)[0, 1])}

bias = float(x.mean() - y.mean())
rmse_unc = float(np.sqrt(np.mean((x - y) ** 2)))
res = {
    "n_frames": int(len(y)),
    "reference": {"mean": float(y.mean()), "sd": float(y.std(ddof=1)),
                  "rms": float(np.sqrt(np.mean(y ** 2)))},
    "uncorrected": {"mean": float(x.mean()), "sd": float(x.std(ddof=1)),
                    "rmse": rmse_unc, "bias": bias,
                    "bias_share_of_mse": float(bias ** 2 / rmse_unc ** 2)},
    "scale_only": dict(alpha=ALPHA_SCALE, **out_stats(ALPHA_SCALE * x)),
    "two_param": dict(alpha=A2, beta=B2, **out_stats(A2 * x + B2)),
    "constant": {"value": CONST, "rmse": float(np.sqrt(np.mean((CONST - y) ** 2)))},
    "rms_ratio_load_to_reference": 47.3838 / 22.3471,
}
OUT.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(res, indent=2, ensure_ascii=False))
