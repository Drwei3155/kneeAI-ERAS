# 代码版本锁定指南（Git Snapshot）

投稿需要「可复现」，必须把当前代码锁定为一个可引用的版本（commit hash）。
当前 `kneeAI-ERAS/` 不是 git 仓库，请按以下步骤在 **WSL** 中执行。

---

## 0. 为什么必须做

论文里的所有数字（RMSE 26.78、WAI 0.993 等）都由**当前代码**算出。若不加版本锁定，
审稿人拿到你公开的代码后无法对应到产生这些数字的确切版本。commit hash 就是
「哪一版代码产生了这些数字」的证明。

---

## 1. 初始化并提交

```bash
cd /mnt/e/muscle/ke9.0/kneeAI-ERAS

git init
git config user.name  "你的名字"      # ← 改
git config user.email "你的邮箱"      # ← 改

# 先创建 .gitignore（见下方第 2 节），再提交
git add .
git commit -m "Snapshot: authoritative analysis for Frontiers submission (RMSE 26.78 N·m, held-out GBM)"
```

---

## 2. .gitignore 内容（新建 `kneeAI-ERAS/.gitignore`）

```gitignore
# 原始数据（AddBiomechanics 公开数据，不进仓库）
open source data/
*.b3d

# 第三方源码
nimblephysics-master/

# Python 环境与缓存
.venv/
__pycache__/
*.pyc

# 日志与临时
*.log
```

> **保留** `experiments/results/run_addbiomech/ab06_trials/`（中间 CSV）和
> `core/models/gbm_correction_heldout.pkl`（模型），审稿人 clone 后无需 WSL 提取
> b3d 即可直接跑 Step 2/3（见 `reproduce.md`）。

---

## 3. 拿到 commit hash

```bash
git log --oneline -1
# 输出形如： a1b2c3d Snapshot: authoritative analysis ...
```

把 `a1b2c3d` 这个 **commit hash** 填入论文 `main.tex` 的 Reproducibility / Data Availability 段（占位符 `[commit-hash]`）。

---

## 4. 推送到 GitHub（投稿前）

```bash
# 先在 github.com 建一个空仓库（如 kneeAI-ERAS），然后：
git remote add origin https://github.com/<你的用户名>/kneeAI-ERAS.git
git branch -M main
git push -u origin main
```

之后把仓库 URL 填入论文，并在 Zenodo 上对 release 存档以获取 DOI（占位符 `[zenodo-doi]`）。
