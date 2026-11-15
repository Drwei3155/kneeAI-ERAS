"""
核对边界核查：
(B) 参考文献编号与正文引用的对应 —— 每个 \citep/\citealt key 是否在 library.bib 中、是否被 \bibliography 收录
(C) LaTeX 交叉引用 —— \ref/\label 是否配对，有无未定义引用
(D) 正文中"归因于某文献"的数值断言清单 —— 逐条列出供人工核验
"""
import os, re, json, collections

MF = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
TEX = open(os.path.join(MF, "main.tex"), encoding="utf-8").read()
BIB = open(os.path.join(MF, "references", "library.bib"), encoding="utf-8").read()
BBL = open(os.path.join(MF, "main.bbl"), encoding="utf-8").read()

print("=" * 100)
print("(B) 参考文献对应核查")
print("=" * 100)

bib_keys = set(re.findall(r"@\w+\{([^,]+),", BIB))
bbl_keys = set(re.findall(r"\\bibitem\[[^\]]*\]\{([^}]+)\}", BBL))

# 抽取正文所有 \citep{...} / \citealt{...} / \citet{...}
cited = collections.Counter()
for m in re.finditer(r"\\cite[a-z]*\{([^}]+)\}", TEX):
    for k in m.group(1).split(","):
        k = k.strip()
        if k:
            cited[k] += 1

print(f"library.bib 条目        : {len(bib_keys)}")
print(f"main.bbl 已排版条目      : {len(bbl_keys)}")
print(f"正文被引用 key 数        : {len(cited)}  (总计 {sum(cited.values())} 处引用)")
print()

missing_bib = sorted(k for k in cited if k not in bib_keys)
print(f"❌ 正文引用但 library.bib 中不存在 : {len(missing_bib)}  {missing_bib if missing_bib else '（无）'}")

missing_bbl = sorted(k for k in cited if k not in bbl_keys)
print(f"❌ 正文引用但未进入 main.bbl       : {len(missing_bbl)}  {missing_bbl if missing_bbl else '（无）'}")

uncited = sorted(k for k in bib_keys if k not in cited)
print(f"⚠️  library.bib 中有但正文未引用    : {len(uncited)}")
for k in uncited:
    print(f"      {k}")

print()
print("=" * 100)
print("(C) LaTeX 交叉引用核查")
print("=" * 100)
labels = set(re.findall(r"\\label\{([^}]+)\}", TEX))
refs = collections.Counter(re.findall(r"\\(?:ref|eqref|autoref)\{([^}]+)\}", TEX))
print(f"\\label 定义数 : {len(labels)}")
print(f"\\ref  使用数 : {sum(refs.values())}  (不同 key {len(refs)})")
undef = sorted(k for k in refs if k not in labels)
print(f"❌ \\ref 指向不存在的 label : {len(undef)}  {undef if undef else '（无）'}")
unused = sorted(k for k in labels if k not in refs)
print(f"⚠️ 定义了但未被引用的 label : {len(unused)}  {unused if unused else '（无）'}")

print()
print("=" * 100)
print("(D) 正文中\"归因于文献\"的数值断言（需人工核验原文献）")
print("=" * 100)
# 找含数字 + \citep 的句子
sentences = re.split(r"(?<=[.])\s+", re.sub(r"\s+", " ", TEX))
pat = re.compile(r"\\cite[a-z]*\{")
hits = []
for s in sentences:
    if pat.search(s) and re.search(r"\d", s):
        # 去掉 LaTeX 噪声后输出
        t = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?(\{[^}]*\})?", " ", s)
        t = re.sub(r"[${}~\\]", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        if len(t) > 40:
            hits.append(t)
print(f"共 {len(hits)} 条含数值的引用句：\n")
for i, h in enumerate(hits, 1):
    print(f"{i:2d}. {h[:230]}")
