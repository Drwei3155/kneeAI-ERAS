#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""环境与依赖检查（供手动终端运行）。"""
import sys
print("Python:", sys.version)
mods = ["numpy", "pandas", "scipy", "sklearn", "matplotlib"]
for m in mods:
    try:
        mod = __import__(m)
        print(f"  [OK] {m} {getattr(mod, '__version__', '?')}")
    except Exception as e:
        print(f"  [FAIL] {m}: {e}")

try:
    import nimblephysics
    print(f"  [OK] nimblephysics {getattr(nimblephysics, '__version__', '?')}")
except Exception as e:
    print(f"  [FAIL] nimblephysics: {e}")
    print("   (GRF 实测数据在 b3d 中，需要 nimblephysics 才能读取)")

from pathlib import Path
PROJECT = Path(__file__).resolve().parent.parent
model = PROJECT / "core" / "models" / "gbm_correction_heldout.pkl"
print("Model exists:", model.exists(), "->", model)
trials = PROJECT / "experiments" / "results" / "run_addbiomech" / "ab06_trials"
n_kin = list(trials.rglob("*_kinematics.csv"))
print("AB06 trial kinematics files:", len(n_kin))
