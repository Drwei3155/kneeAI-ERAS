#!/usr/bin/env python3
"""
audit_language.py — 稿件语言中的 AI 特征量化
================================================================================
目的
----------------------------------------------------------------------------
人类学术写作与 LLM 生成文本在若干**可计数**的文体特征上存在系统差异。本脚本
把这些特征量化，作为改写的依据与改后效果的度量。

注意: 这些是**统计倾向**而非判据。单一特征不构成证据; 多项同时偏高才值得改写。
本脚本只报告计数与密度, 不做价值判断。

特征清单 (及为何可疑)
----------------------------------------------------------------------------
  1. em-dash (---/—) 密度          LLM 偏爱用破折号插入补充说明
  2. 三连排比 (A, B, and C)         LLM 偏爱三项并列以求"完整感"
  3. "not X but Y" / "rather than"  公式化对比句
  4. 空泛强调词                     robust / comprehensive / novel / seamless /
                                    crucial / pivotal / delve / leverage /
                                    underscore / highlight / showcase / paradigm
  5. 段落起手连接词                 Moreover / Furthermore / Additionally /
                                    Notably / Importantly / Overall
  6. 自我评价式措辞                 "to our knowledge" / "it is worth noting"
  7. 名词化堆叠                     -tion/-ment/-ance 密度
  8. 句子长度分布                   过均匀(低方差)是 LLM 特征
  9. 段落长度分布                   过均匀
 10. "the fact that" / "in order to" 等冗语
 11. 被动语态密度
 12. 冒号引出列表的句式

输出: experiments/results/language_audit.json
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
TEX = PROJECT / "experiments" / "manuscript_frontiers" / "main.tex"
OUT = PROJECT / "experiments" / "results" / "language_audit.json"


def strip_latex(t: str) -> str:
    """取出正文自然语言: 去注释、数学、命令、表格环境。"""
    t = re.sub(r"(?m)^\s*%.*$", " ", t)                    # 注释
    t = re.sub(r"\\begin\{(figure|table|tabular|thebibliography|abstract)\}.*?"
               r"\\end\{\1\}", " ", t, flags=re.S)          # 浮动体
    t = re.sub(r"\$[^$]*\$", " MATH ", t)                   # 行内数学
    t = re.sub(r"\\cite[a-z]*\{[^}]*\}", " CITE ", t)
    t = re.sub(r"\\ref\{[^}]*\}", " REF ", t)
    t = re.sub(r"\\label\{[^}]*\}", " ", t)
    t = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?(\{[^{}]*\})?", " ", t)
    t = re.sub(r"[{}\\~]", " ", t)
    return t


def sentences(text: str):
    # 保护缩写与小数
    s = re.sub(r"\b(et al|e\.g|i\.e|vs|cf|approx|Fig|No)\.", r"\1<DOT>", text)
    s = re.sub(r"(\d)\.(\d)", r"\1<DOT>\2", s)
    parts = re.split(r"(?<=[.!?])\s+", s)
    return [p.replace("<DOT>", ".").strip() for p in parts if len(p.strip()) > 25]


def main():
    raw = TEX.read_text(encoding="utf-8")
    # 正文范围: Introduction 到 Conclusion 之前(排除参考文献)
    i = raw.find(r"\section{Introduction}")
    j = raw.find(r"\section*{Ethics Statement}")
    body = raw[i:j] if i > 0 and j > i else raw
    text = strip_latex(body)
    text = re.sub(r"\s+", " ", text)

    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", text)
    nw = len(words)
    sents = sentences(text)
    paras = [p for p in re.split(r"\n\s*\n", body) if len(strip_latex(p).split()) > 30]
    plens = [len(strip_latex(p).split()) for p in paras]

    def cnt(pat, flags=re.I):
        return len(re.findall(pat, text, flags))

    feats = {}

    # 1. 破折号
    feats["em_dash"] = {
        "count": cnt(r"---|—"),
        "per_1000w": round(cnt(r"---|—") / nw * 1000, 1),
        "note": "LLM 偏爱破折号插入语; 人类学术写作通常 1-3/1000 词",
    }

    # 2. 三连排比
    tri = re.findall(r"\b(\w+), (\w+),? and (\w+)\b", text)
    feats["tricolon"] = {
        "count": len(tri),
        "per_1000w": round(len(tri) / nw * 1000, 1),
        "examples": [" ".join(t) for t in tri[:6]],
    }

    # 3. 公式化对比
    feats["formulaic_contrast"] = {
        "not_X_but_Y": cnt(r"\bnot\s+\w+[\w\s]{0,30}\bbut\b"),
        "rather_than": cnt(r"\brather than\b"),
        "as_opposed_to": cnt(r"\bas opposed to\b"),
    }

    # 4. 空泛强调词
    bloated = ["robust", "comprehensive", "novel", "seamless", "crucial", "pivotal",
               "delve", "leverage", "underscore", "highlight", "showcase", "paradigm",
               "holistic", "nuanced", "intricate", "meticulous", "vital", "key",
               "landscape", "realm", "furthermore", "moreover", "additionally"]
    bc = Counter()
    for w in bloated:
        c = cnt(r"\b" + w + r"\w*\b")
        if c:
            bc[w] = c
    feats["bloated_words"] = {"total": sum(bc.values()), "detail": dict(bc.most_common())}

    # 5. 段落起手连接词
    starts = Counter()
    for p in paras:
        first = strip_latex(p).strip().split()
        if first:
            w = re.sub(r"[^A-Za-z]", "", first[0])
            if w:
                starts[w] += 1
    feats["paragraph_openers"] = dict(starts.most_common(12))

    # 6. 自我评价措辞
    feats["self_referential"] = {
        "to_our_knowledge": cnt(r"to our knowledge"),
        "it_is_worth_noting": cnt(r"it is worth noting|it should be noted|notably,"),
        "importantly": cnt(r"\bimportantly\b"),
        "interestingly": cnt(r"\binterestingly\b"),
    }

    # 7. 名词化
    nom = len(re.findall(r"\b\w+(tion|ment|ance|ence|ity|ness)\b", text, re.I))
    feats["nominalisation"] = {"count": nom, "per_1000w": round(nom / nw * 1000, 1)}

    # 8-9. 句长/段长分布
    slens = [len(s.split()) for s in sents]
    import statistics as st
    feats["sentence_length"] = {
        "n": len(slens),
        "mean": round(st.mean(slens), 1) if slens else 0,
        "sd": round(st.pstdev(slens), 1) if slens else 0,
        "cv_pct": round(st.pstdev(slens) / st.mean(slens) * 100, 1) if slens else 0,
        "note": "CV 偏低(<35%)提示句式过于均匀",
    }
    feats["paragraph_length"] = {
        "n": len(plens),
        "mean": round(st.mean(plens), 1) if plens else 0,
        "sd": round(st.pstdev(plens), 1) if plens else 0,
    }

    # 10. 冗语
    feats["wordiness"] = {
        "the_fact_that": cnt(r"the fact that"),
        "in_order_to": cnt(r"in order to"),
        "due_to_the_fact": cnt(r"due to the fact"),
        "a_number_of": cnt(r"a number of"),
        "in_terms_of": cnt(r"in terms of"),
        "with_respect_to": cnt(r"with respect to"),
        "it_is_important_to": cnt(r"it is important to"),
    }

    # 11. 被动语态
    feats["passive_voice"] = {
        "count": cnt(r"\b(was|were|is|are|be|been|being)\s+\w+(ed|en)\b"),
        "per_1000w": round(cnt(r"\b(was|were|is|are|be|been|being)\s+\w+(ed|en)\b") / nw * 1000, 1),
    }

    # 12. 冒号引出
    feats["colon_lists"] = cnt(r":\s+(The|This|These|It)\b")

    out = {"meta": {"words": nw, "sentences": len(sents), "paragraphs": len(paras)},
           "features": feats}

    print("=" * 78)
    print(f"语言特征 (正文 {nw} 词 / {len(sents)} 句 / {len(paras)} 段)")
    print("=" * 78)
    print(f"  破折号            {feats['em_dash']['count']:>4}  ({feats['em_dash']['per_1000w']}/1000词)")
    print(f"  三连排比          {feats['tricolon']['count']:>4}  ({feats['tricolon']['per_1000w']}/1000词)")
    print(f"  not-X-but-Y       {feats['formulaic_contrast']['not_X_but_Y']:>4}")
    print(f"  rather than       {feats['formulaic_contrast']['rather_than']:>4}")
    print(f"  空泛强调词        {feats['bloated_words']['total']:>4}  {feats['bloated_words']['detail']}")
    print(f"  名词化            {feats['nominalisation']['count']:>4}  ({feats['nominalisation']['per_1000w']}/1000词)")
    print(f"  句长 CV           {feats['sentence_length']['cv_pct']:>5}%  (均 {feats['sentence_length']['mean']} 词)")
    print(f"  被动语态          {feats['passive_voice']['count']:>4}  ({feats['passive_voice']['per_1000w']}/1000词)")
    print(f"  冗语合计          {sum(feats['wordiness'].values()):>4}  {feats['wordiness']}")
    print(f"  自我评价措辞      {sum(feats['self_referential'].values()):>4}  {feats['self_referential']}")
    print(f"  冒号引出          {feats['colon_lists']:>4}")
    print()
    print(f"  段落起手词: {feats['paragraph_openers']}")
    print()
    print(f"  三连排比示例: {feats['tricolon']['examples']}")

    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
