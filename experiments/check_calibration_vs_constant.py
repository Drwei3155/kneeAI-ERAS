# -*- coding: utf-8 -*-
"""check_calibration_vs_constant.py — 标定后的输出到底是不是"接近常数"？"""
import sys
from pathlib import Path

import numpy as np

PROJECT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS")
CACHE = PROJECT / "experiments" / "results" / "_engine_feature_cache.npz"

z = np.load(CACHE, allow_pickle=True)
Mraw, GT = z["Mraw_ev"], z["GT_ev"]
seg = z["seg_ev"]
keep = np.zeros(len(Mraw), dtype=bool)
off = 0
for n in seg:
    keep[off:off + n] = True
    off += n
m = keep & (GT != 0)
x, y = Mraw[m], GT[m]
print("frames:", len(x))
print("M_net  mean %+.2f  sd %.2f  rms %.2f" % (x.mean(), x.std(), np.sqrt(np.mean(x ** 2))))
print("GT     mean %+.2f  sd %.2f  rms %.2f" % (y.mean(), y.std(), np.sqrt(np.mean(y ** 2))))
print("r(M_net,GT) = %.4f" % np.corrcoef(x, y)[0, 1])
print("OLS slope of GT on M_net = %.5f  (1/slope = %.1f)" %
      (np.polyfit(x, y, 1)[0], 1 / np.polyfit(x, y, 1)[0]))

# 仅尺度标定（Q1 全数据拟合的 alpha = 0.09665）
a = 0.09665481949625974
e = a * x
print("\n[scale only] alpha=%.5f -> out mean %+.2f sd %.2f rms %.2f | RMSE %.3f | r %.4f" %
      (a, e.mean(), e.std(), np.sqrt(np.mean(e ** 2)),
       np.sqrt(np.mean((e - y) ** 2)), np.corrcoef(e, y)[0, 1]))

# 两参数（Q1: alpha=0.0523, beta=3.127）
a2, b2 = 0.05230039205323107, 3.1271135203845337
e2 = a2 * x + b2
print("[2-param]     out mean %+.2f sd %.2f rms %.2f | RMSE %.3f | r %.4f" %
      (e2.mean(), e2.std(), np.sqrt(np.mean(e2 ** 2)),
       np.sqrt(np.mean((e2 - y) ** 2)), np.corrcoef(e2, y)[0, 1]))

# 常数预测器
c = y.mean()
print("[constant]    out mean %+.2f sd %.2f | RMSE %.3f" % (c, 0.0, np.sqrt(np.mean((c - y) ** 2))))

# 逐 trial 的 trial-mean 相关（标定是否保留排序信息）
off = 0
mt, gt_t = [], []
for n in seg:
    xx = Mraw[off:off + n]; yy = GT[off:off + n]
    k = ~np.isnan(xx) & ~np.isnan(yy) & (yy != 0)
    if k.sum() >= 20:
        mt.append(xx[k].mean()); gt_t.append(yy[k].mean())
    off += n
mt, gt_t = np.array(mt), np.array(gt_t)
print("\nbetween-trial: r(M_net trial mean, GT trial mean) = %.3f" % np.corrcoef(mt, gt_t)[0, 1])
