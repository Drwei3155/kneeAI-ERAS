#!/usr/bin/env bash
# final_check.sh — 收尾验证
set -u
echo "===== 身份 ====="
echo "  whoami = $(id -un)   uid = $(id -u)"
echo
echo "===== 关键包 ====="
/home/liu/venv-b3d/bin/python - <<'PYEOF'
import nimblephysics, torch, numpy, scipy
print("  nimblephysics OK")
print("  torch        ", torch.__version__)
print("  numpy        ", numpy.__version__)
print("  scipy        ", scipy.__version__)
PYEOF
echo
echo "===== 实测读 b3d ====="
/home/liu/venv-b3d/bin/python - <<'PYEOF'
import nimblephysics as nimble
p = "/mnt/e/muscle/ke9.0/open source data/AB06/AB06_split0.b3d"
s = nimble.biomechanics.SubjectOnDisk(p)
print("  打开 %s: sex=%s H=%.2f m=%.1f kg, %d trials, %d DOF"
      % (p.split("/")[-1], s.getBiologicalSex(), s.getHeightM(),
         s.getMassKg(), s.getNumTrials(), s.getNumDofs()))
PYEOF
echo
echo "===== 缓存位置 ====="
echo "  pip cache dir = $(pip cache dir 2>/dev/null)"
echo "  /var/cache/pip: $(du -sh /var/cache/pip 2>/dev/null | cut -f1)"
echo "  /root/.cache  : $(du -sh /root/.cache 2>/dev/null | cut -f1)"
echo "  /home/liu/.cache: $(du -sh /home/liu/.cache 2>/dev/null | cut -f1)"
echo
echo "===== WSL 磁盘归属 ====="
echo "  ext4.vhdx = /mnt/e/WSL/Ubuntu/ext4.vhdx (E 盘)  大小 $(ls -lh /mnt/e/WSL/Ubuntu/ext4.vhdx | awk '{print $5}')"
echo "  /mnt/e/WSL/cache 是否已清除: $([ -e /mnt/e/WSL/cache ] && echo 否 || echo 是)"
