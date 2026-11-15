#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_all_checks.py — 一次性运行全部核验脚本并汇总
"""
import subprocess, sys, os

# 本机控制台可能是 GBK；子进程摘要里偶尔含无法编码的替换字符。仅放宽输出编码，
# 不改变任何判定逻辑或退出码。
try:
    sys.stdout.reconfigure(errors="replace")
except Exception:
    pass

EXP = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments"
PY = r"E:\muscle\ke9.0\.venv\Scripts\python.exe"
SCRIPTS = ["verify_cn_sync.py", "verify_en_cn_roundtrip.py", "check_cites.py",
           "verify_bib_consistency.py", "verify_final_manuscript.py",
           "verify_manuscript_claims.py", "audit_metric_definitions.py",
           "verify_internal_coherence.py", "verify_labels.py", "audit_cn_prose.py",
           "scan_cn_damage.py", "verify_tier1_edit.py",
           # v3：载荷替换 / 标定分析的新增数字必须与 results/*.json 逐项一致
           "verify_v3_numbers.py",
           # reference-audit consistency: recomputes every figure asserted in
           # reference_audit/*.md from data/audit_ledger.json
           "verify_audit_report.py"]

fail = []

# 子脚本会打印 ✅/⚠️ 等字符；本机控制台若为 GBK，子进程会因编码错误而异常退出，
# 被误判为 FAIL。强制子进程用 UTF-8 输出（父进程已按 UTF-8 解码），不改变判定。
CHILD_ENV = dict(os.environ)
CHILD_ENV.setdefault("PYTHONIOENCODING", "utf-8")

for s in SCRIPTS:
    p = os.path.join(EXP, s)
    if not os.path.exists(p):
        print("[MISSING] %s" % s); continue
    r = subprocess.run([PY, p], cwd=EXP, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=CHILD_ENV)
    tail = [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]
    summ = " | ".join(tail[-2:])[:150] if tail else ""
    tag = "PASS" if r.returncode == 0 else "FAIL"
    if r.returncode != 0:
        fail.append(s)
    print("[%s] %-32s %s" % (tag, s, summ))

print()
print("失败脚本: %s" % (", ".join(fail) if fail else "无"))

# ---------------------------------------------------------------- 投稿就绪闸门
# 与上面的核验脚本分开：SCRIPTS 检验的是「代码与稿件本身是否自洽」，
# 闸门检验的是「投稿材料是否备齐」。因此闸门结果不改变本脚本的退出码，
# 否则任何未填的占位符都会让开发期的核验套件变红。
GATES = [("submission_readiness.py", "投稿就绪（占位符/标题/基金/字数/git）"),
         ("verify_build_freshness.py", "编译产物新鲜度（PDF 是否新于源文件）")]
print()
print("投稿就绪闸门（不计入上面的退出码）:")
for s, label in GATES:
    p = os.path.join(EXP, s)
    if not os.path.exists(p):
        print("  [MISSING] %s" % s)
        continue
    r = subprocess.run([PY, p], cwd=EXP, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=CHILD_ENV)
    tail = [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]
    blk = [l for l in tail if l.startswith("阻塞项")]
    w = [l for l in tail if l.startswith("警告")]
    verdict = "READY" if r.returncode == 0 else "NOT-READY"
    print("  [%s] %-26s %s | %s" % (
        verdict, s, blk[0] if blk else "", w[0] if w else ""))

sys.exit(1 if fail else 0)
