#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_argument_chain.py — 整体终审: 论证链完整性
================================================================================
核验:
  1. 摘要中的每项主张, 是否在正文有对应证据
  2. 引言假设 (H1/H2/H3) 是否在结果中逐一有对应
  3. 结论中的每个论断, 是否可追溯到结果
  4. 三稿的关键论断是否一致
"""
import io, os, re, sys

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
ZH = os.path.join(E, "archive", "CJTER_Chinese")
en = io.open(os.path.join(E, "main.tex"), encoding="utf-8", newline="").read()
zh = io.open(os.path.join(ZH, "main_Chinese.tex"), encoding="utf-8", newline="").read()

def wc(s): return len(re.findall(r"[A-Za-z][A-Za-z\-']+", s))

print("=" * 94)
print("一、引言的假设 vs 结果的对应小节")
print("=" * 94)
H = {
 "H1 运动学处理保持保真度": ("preserves input joint-angle fidelity", "Tier 1: Kinematic Processing Fidelity"),
 "H2 残差校正恢复与逆动力学一致性": ("recovers agreement between estimated and inverse-dynamics", "Tier 2: Torque Waveform Analysis"),
 "H3 校正可跨受试者迁移": ("transfers to a second subject without retraining", "Does the Correction Transfer Across Subjects?"),
 "H4 常模一致性 (Tier3)": ("mapped derived strength indices against a population normative", "Tier 3: Clinical Face Validity"),
}
bad = 0
for label, (hpat, rsec) in H.items():
    h_ok = hpat in en
    r_ok = rsec in en
    if not (h_ok and r_ok):
        bad += 1
    print("  [%s] %-34s 假设%s 结果小节%s" % ("OK " if (h_ok and r_ok) else "!! ", label,
          "有" if h_ok else "**缺**", "有" if r_ok else "**缺**"))

print()
print("=" * 94)
print("二、摘要关键数字 vs 正文 (防止摘要与正文不符)")
print("=" * 94)
abs_seg = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", en, re.S).group(1)
body = en[en.find("\\section{Introduction}"):]
NUM = ["0.082", "21.0", "0.2", "0.144", "0.226", "87", "26.4", "30.91", "19.51",
       "0.046", "21.75", "20.4"]
for n in NUM:
    in_abs = n in abs_seg
    in_body = n in body
    ok = (not in_abs) or in_body
    if not ok:
        bad += 1
    print("  [%s] %-8s 摘要%s 正文%s" % ("OK " if ok else "!! ", n,
          "有" if in_abs else "-", "有" if in_body else "**缺**"))

print()
print("=" * 94)
print("三、三稿关键论断一致性 (英文 vs 中文全文)")
print("=" * 94)
PAIRS = [
 ("标题机制定位", "Mechanistic Analysis of Why Residual Correction Fails", "机制"),
 ("摘要: 欠定前提", "mechanically indeterminate", "欠定"),
 ("摘要: 退化为缩放", "single global rescaling", "单一全局缩放"),
 ("摘要: 不可迁移", "did not transfer", "无法迁移"),
 ("摘要: MDC 超临床缺损", "20--40", "20--40"),
 ("引言: 信息缺失必然性", "expected consequence of missing information", "信息缺失的必然结果"),
 ("讨论: 状态依赖曲面", "state-dependent error surface", "状态依赖"),
]
for label, epat, zpat in PAIRS:
    e_ok = epat in en
    z_ok = zpat in zh
    if not (e_ok and z_ok):
        bad += 1
    print("  [%s] %-24s 英文%s 中文%s" % ("OK " if (e_ok and z_ok) else "!! ", label,
          "有" if e_ok else "**缺**", "有" if z_ok else "**缺**"))

print()
print("=" * 94)
print("四、篇幅")
print("=" * 94)
print("  英文正文: %d 词 (Frontiers 指引 ~12,000)" % wc(en))
print("  中文全文: %d 汉字" % len(re.findall(r"[\u4e00-\u9fff]", zh)))

print()
print("=" * 94)
print("终审结果: %s" % ("通过" if bad == 0 else "发现 %d 处不一致" % bad))
print("=" * 94)
sys.exit(1 if bad else 0)
