#!/usr/bin/env python3
"""
list_ab06_trial_names.py — 列出 AB06 各 split 每个 trial 的名称和长度
"""
import sys, json
from pathlib import Path

try:
    import nimblephysics as nimble
except ImportError:
    try:
        import nimblephysics_libs._nimblephysics as nimble
    except ImportError:
        print("nimblephysics not importable")
        sys.exit(1)

# 先尝试 open source data/AB06/，再试 open source data/
base = Path(__file__).resolve().parent.parent.parent / "open source data"
b3d_dir = base / "AB06"
b3d_files = sorted(b3d_dir.glob("AB06_split*.b3d"))
if not b3d_files:
    b3d_dir = base
    b3d_files = sorted(b3d_dir.glob("AB06_split*.b3d"))
if not b3d_files:
    b3d_files = sorted(base.rglob("AB06_split*.b3d"))

for b3d_path in b3d_files:
    split_name = b3d_path.stem
    subject = nimble.biomechanics.SubjectOnDisk(str(b3d_path))
    n_trials = subject.getNumTrials()
    mass = subject.getMassKg()
    height = subject.getHeightM() if hasattr(subject, 'getHeightM') else '?'

    print(f"\n{'='*60}")
    print(f"  {split_name}  (mass={mass}kg, height={height}m, {n_trials} trials)")
    print(f"{'='*60}")
    print(f"  {'Trial':<6} {'Name':<35} {'Frames':<8} {'OrigName'}")
    print(f"  {'-'*6} {'-'*35} {'-'*8} {'-'*30}")

    for t in range(n_trials):
        n_frames = subject.getTrialLength(t)
        try:
            name = subject.getTrialName(t)
        except:
            name = "N/A"
        try:
            orig = subject.getTrialOriginalName(t)
        except:
            orig = "N/A"
        print(f"  {t:<6} {str(name):<35} {n_frames:<8} {orig}")
