# -*- coding: utf-8 -*-
"""
Replace the six author lists that PubMed AND Crossref jointly contradict.

Evidence for each correction is the PubMed record (Last Name + Fore Name) for the
PMID the DOI resolves to; Crossref's independently deposited author list agrees
in every case. Nothing is guessed.

After running this, run normalize_bib.py to restore consistent field layout.
"""
import re
from pathlib import Path

BIB = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\references\library.bib")

# key -> (new author field, PMID, why)
FIXES = {
    "chen2020koaprevalence": (
        "Li, Danhui and Li, Shengjie and Chen, Qiang and Xie, Xuesheng", "32766258",
        "bib had 5 authors starting with Chen; PubMed and Crossref both give "
        "Li D, Li S, Chen Q, Xie X (4 authors)"),
    "liao2023epidemiology": (
        "Sun, Weiyi and Yuwen, Peizhi and Yang, Xuemei and Chen, Wei and Zhang, Yingze",
        "36788580",
        "bib had 7 unrelated authors; PubMed and Crossref both give "
        "Sun W, Yuwen P, Yang X, Chen W, Zhang Y (5 authors)"),
    "navandar2020aclbarriers": (
        "Walker, Adam and Hing, Wayne and Lorimer, Anna", "32681200",
        "bib had Navandar/Veiga/Torres/Chorro/Navarro; PubMed and Crossref both "
        "give Walker A, Hing W, Lorimer A (3 authors)"),
    "mizner2005quadriceps": (
        "Mizner, Ryan L. and Petterson, Stephanie C. and Snyder-Mackler, Lynn", "16108583",
        "bib added two authors (Stevens, Vandenborne) not on the paper; "
        "PubMed and Crossref both give 3 authors"),
    "patoz2021grf": (
        "Patoz, Aur{\\'e}lien and Lussiana, Thibault and Breine, Bastiaan and "
        "Gindre, Cyrille and Malatesta, Davide", "34325223",
        "bib omitted the fifth author (Malatesta D); PubMed and Crossref both give 5"),
    "zhao2023smartphone": (
        "Zhao, Runkai and Cheng, Long and Zheng, Qingyuan and Lv, Yicun and "
        "Wang, Yi-Ming and Ni, Ming and Ren, Peng and Feng, Zeyu and Ji, Quanbo and "
        "Zhang, Guoqiang", "37572720",
        "bib omitted the last two authors (Ji Q, Zhang G); PubMed and Crossref both give 10"),
}

text = BIB.read_text(encoding="utf-8")


def author_span(text, key):
    m = re.search(r"@\w+\{\s*" + re.escape(key) + r"\s*,", text)
    if not m:
        return None
    i = m.end()
    depth = 1
    while i < len(text) and depth:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
        i += 1
    body_start = m.end()
    body = text[body_start:i - 1]
    fm = re.search(r"(?m)^(\s*)author\s*=\s*\{", body)
    if not fm:
        return None
    j = fm.end()
    depth = 1
    while j < len(body) and depth:
        if body[j] == "{":
            depth += 1
        elif body[j] == "}":
            depth -= 1
        j += 1
    return (body_start + fm.end(), body_start + j - 1,
            " ".join(body[fm.end():j - 1].split()), fm.group(1))


for key, (new, pmid, why) in FIXES.items():
    sp = author_span(text, key)
    if not sp:
        print("!! %s: author field not found" % key)
        continue
    start, end, old, indent = sp
    print("=" * 100)
    print(key)
    print("  WHY   : %s" % why)
    print("  PMID  : https://pubmed.ncbi.nlm.nih.gov/%s/" % pmid)
    print("  BEFORE: %s" % old)
    print("  AFTER : %s" % new)
    text = text[:start] + new + text[end:]

BIB.write_text(text, encoding="utf-8")
keys = re.findall(r"@\w+\{\s*([^,]+),", text)
print("\nentries %d (unique %d), brace balance %d"
      % (len(keys), len(set(keys)), text.count("{") - text.count("}")))
print("wrote", BIB)
