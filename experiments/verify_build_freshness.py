# -*- coding: utf-8 -*-
"""
Verify that every manuscript PDF is NEWER than its .tex source.

"We recompiled it" is only true if the PDF timestamp is later than the source's.
Also reports page count and any leftover .bak / auxiliary confusion.
"""
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# 本机控制台默认 GBK，打印 ✅ 会抛 UnicodeEncodeError；只放宽输出编码，不改变判定。
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

MF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers")
CN = MF / "archive" / "CJTER_Chinese"

TARGETS = [
    ("英文主稿",        MF / "main.tex",                            MF / "main.pdf"),
    ("参考文献 (bibtex)", None,                                     MF / "main.bbl"),
    ("封面信",          MF / "cover_letter.tex",                     MF / "cover_letter.pdf"),
    ("补充材料",        MF / "supplementary" / "supplementary.tex",  MF / "supplementary" / "supplementary.pdf"),
    ("中文全稿",        CN / "main_Chinese.tex",                     CN / "main_Chinese.pdf"),
    ("中文短稿",        CN / "main_CJTER.tex",                       CN / "main_CJTER.pdf"),
]

print("=" * 104)
print("PDF 与源文件的编译新鲜度")
print("=" * 104)
print("%-16s %-22s %-22s %-6s %s" % ("稿件", "源文件时间", "PDF 时间", "页数", "状态"))
print("-" * 104)

stale = []
for label, tex, pdf in TARGETS:
    if tex is None:
        # bibtex output: compare against library.bib
        tex = MF / "references" / "library.bib"
    if not pdf.exists():
        print("%-16s %-22s %-22s %-6s %s" % (label, "-", "缺失", "-", "❌ PDF 不存在"))
        stale.append(label)
        continue
    t_tex = tex.stat().st_mtime if tex.exists() else 0
    t_pdf = pdf.stat().st_mtime
    pages = "-"
    if pdf.suffix == ".pdf":
        log = pdf.with_suffix(".log")
        if log.exists():
            m = re.search(r"Output written on .*?\((\d+) pages?", log.read_text(
                encoding="utf-8", errors="replace"))
            if m:
                pages = m.group(1)
    ok = t_pdf >= t_tex
    if not ok:
        stale.append(label)
    print("%-16s %-22s %-22s %-6s %s" % (
        label,
        datetime.fromtimestamp(t_tex).strftime("%m-%d %H:%M:%S"),
        datetime.fromtimestamp(t_pdf).strftime("%m-%d %H:%M:%S"),
        pages,
        "✅ 已更新" if ok else "❌ PDF 早于源文件"))

print("-" * 104)
print()
if stale:
    print("需要重新编译: %s" % "、".join(stale))
else:
    print("全部 PDF 均新于其源文件。")

# ---------------------------------------------------------------- 内容抽查
print()
print("=" * 104)
print("关键改动是否已进入编译产物 (从 PDF 提取文本后检索)")
print("=" * 104)
BIN = r"E:\muscle\ke9.0\MiKTeX\miktex\bin\x64\pdftotext.exe"
import tempfile


def pdf_text(p):
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tf:
        out = Path(tf.name)
    subprocess.run([BIN, "-raw", str(p), str(out)], capture_output=True, timeout=180)
    t = out.read_text(encoding="utf-8", errors="replace")
    out.unlink(missing_ok=True)
    return re.sub(r"\s+", " ", t)


CHECKS = {
    "英文主稿": [
        ("新标题",            r"Missing Load Information Does Not Explain the Amplitude Error"),
        ("55.9%",             r"55\.9"),
        ("40.9%",             r"40\.9"),
        ("36.1%",             r"36\.1"),
        ("旧值 43% 已消失",    r"(?<![\d.])43\s?%"),
        ("旧值 56% 已消失",    r"(?<![\d.])56\s?%"),
        ("旧句已消失",         r"community-level settings in China"),
        ("经费角色已消失",      r"Funding Acquisition"),
        ("补充材料指针",        r"Supplementary Section\s*S"),
    ],
    "中文全稿": [
        ("新标题",            r"操作边界：残差校正\s*可迁移波形结构"),
        ("55.9",              r"55\.9"),
        ("40.9",              r"40\.9"),
        ("旧值 43% 已消失",    r"(?<![\d.])43\s?%"),
        ("经费获取已消失",      r"经费获取"),
    ],
    "中文短稿": [
        ("55.9",              r"55\.9"),
        ("40.9",              r"40\.9"),
        ("旧值 43% 已消失",    r"(?<![\d.])43\s?%"),
        ("经费获取已消失",      r"经费获取"),
    ],
    "补充材料": [
        ("S4 GRF",            r"S4\."),
        ("S9",                r"S9\."),
    ],
    "封面信": [
        ("新标题",            r"Missing Load Information Does Not Explain the Amplitude Error"),
        ("旧标题已消失",       r"Lightweight Hill-Type Pipeline for Knee Joint"),
    ],
}

for label, checks in CHECKS.items():
    _, _, pdf = next(t for t in TARGETS if t[0] == label)
    if not pdf.exists():
        print("\n[%s] PDF 缺失" % label)
        continue
    txt = pdf_text(pdf)
    print("\n[%s]  (%d chars)" % (label, len(txt)))
    for name, pat in checks:
        n = len(re.findall(pat, txt))
        want_absent = "已消失" in name
        good = (n == 0) if want_absent else (n > 0)
        print("   %s %-22s 出现 %d 次" % ("✅" if good else "❌", name, n))
