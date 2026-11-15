#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""survey_cn.py — 两个中文稿的结构调查"""
import io, os, re

D = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\archive\CJTER_Chinese"
EN = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.tex"

def load(p):
    return io.open(p, encoding="utf-8", newline="").read()

for fn in ("main_Chinese.tex", "main_CJTER.tex"):
    t = load(os.path.join(D, fn))
    print("=" * 90)
    print(fn, "| chars:", len(t), "| lines:", t.count("\n") + 1)
    # 文档类与宏包
    dc = re.search(r"\\documentclass(\[[^\]]*\])?\{([^}]*)\}", t)
    print("  documentclass:", dc.group(0) if dc else "?")
    pkgs = re.findall(r"\\usepackage(\[[^\]]*\])?\{([^}]*)\}", t)
    print("  usepackage:", ", ".join(p[1] for p in pkgs))
    # 环境
    print("  bibliography env:", "YES" if "thebibliography" in t else "NO")
    # 章节
    secs = re.findall(r"\\(section|subsection|subsubsection)\*?\{([^}]*)\}", t)
    print("  sections:", len([s for s in secs if s[0] == "section"]),
          "| subsections:", len([s for s in secs if s[0] == "subsection"]),
          "| subsubsections:", len([s for s in secs if s[0] == "subsubsection"]))
    # 引用
    cites = re.findall(r"\\cite[a-z]*\{([^}]*)\}", t)
    keys = []
    for c in cites:
        keys += [k.strip() for k in c.split(",")]
    print("  \\cite calls:", len(cites), "| unique keys:", len(set(keys)))
    if keys:
        print("    keys:", sorted(set(keys)))
    bib = re.findall(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}", t)
    print("  \\bibitem entries:", len(bib))
    print("    bib keys:", sorted(bib))
    if bib:
        uncited = sorted(set(bib) - set(keys))
        nodef = sorted(set(keys) - set(bib))
        print("    定义未引用:", uncited)
        print("    引用未定义:", nodef)
    # 标签与引用目标
    labs = re.findall(r"\\label\{([^}]*)\}", t)
    refs = re.findall(r"\\ref\{([^}]*)\}", t)
    print("  labels:", len(labs), "| refs:", len(refs))
    print("    悬空 ref:", sorted(set(refs) - set(labs)))
    print("    孤立 label:", sorted(set(labs) - set(refs)))
    # 图
    figs = re.findall(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]*)\}", t)
    print("  includegraphics:", len(figs))
    for f in figs:
        ok = "OK " if os.path.exists(os.path.normpath(os.path.join(D, f))) else "MISSING"
        print("    [%s] %s" % (ok, f))
    # 数字占位符
    for ph in ("[username]", "[zenodo-doi]", "TODO", "XXX", "占位", "PLACEHOLDER"):
        n = t.count(ph)
        if n:
            print("  占位符 %-14s x%d" % (ph, n))
