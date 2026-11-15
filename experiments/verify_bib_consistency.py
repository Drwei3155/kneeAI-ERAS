#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
verify_bib_consistency.py — 三稿参考文献一致性核验
================================================================================
对比:
  A. 英文 main.bbl           (键名基准)
  B. 中文 main_Chinese.tex
  C. 中文 main_CJTER.tex
核验项:
  1. A 与 B 键集合关系 (允许 B 为 A 的子集, 即存在"待同步"键; 但不允许 B 有 A 没有的键)
  2. C 的每个键是否在 A 中有对应条目 (按 首作者姓 + 年份 匹配)
  3. 对应条目的 年份 / 卷 / 页 是否一致
  4. 报告"待同步"键清单 (英文有、中文无), 供中文稿补齐

退出码: 仅当出现"中文有而英文无"的键、或卷/页不一致 时为 1。
"英文有而中文无"只作提示, 因为英文改稿会先行。
"""
import io, os, re, sys, json, unicodedata

E = r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers"
CN = os.path.join(E, "archive", "CJTER_Chinese")
B = "\\"


def parse(path):
    t = io.open(path, encoding="utf-8").read()
    parts = re.split(B + B + r"bibitem(?:\[[^\]]*\])?\{([^}]*)\}", t)
    out, order = {}, []
    for i in range(1, len(parts), 2):
        k = parts[i].strip()
        b = parts[i + 1]
        b = b.split(B + "end{thebibliography}")[0]
        b = re.sub(B + B + r"bibAnnoteFile\{[^}]*\}", "", b)
        b = re.sub(B + B + r"bibAnnote\{[^}]*\}\{[^}]*\}", "", b)
        b = b.replace(B + "newblock", " ")
        b = re.sub(B + B + r"doi\{([^}]*)\}", r"doi:\1", b)
        b = re.sub(r"\s+", " ", b).strip()
        out[k] = b
        order.append(k)
    return out, order


def norm_last(s):
    """取首作者姓 (可能多词), 去重音、去 LaTeX 转义"""
    toks = s.split()
    out = []
    for raw in toks:
        tok = raw
        trailing_comma = tok.endswith(",")
        tok = tok.rstrip(",")
        tok = re.sub(B + r"[a-zA-Z]+\{?", "", tok)
        tok = tok.replace("{", "").replace("}", "").replace("~", "").replace("^", "")
        bare = tok.rstrip(".")
        is_initial = (len(bare) == 1 and bare.isupper()
                      or (len(bare) <= 3 and bare.isupper() and bare.isalpha())
                      or (tok.endswith(".") and len(bare) <= 2))
        if is_initial:
            break
        tok = unicodedata.normalize("NFKD", tok).encode("ascii", "ignore").decode()
        out.append(tok)
        if trailing_comma or len(out) >= 3:
            break
    return re.sub(r"[^a-z]", "", (" ".join(out) if out else "?").lower())


def fields(body):
    last = norm_last(body)
    y = None
    mg = re.search(r";\s*(\d{4})[a-z]?\s*;", body)
    if mg:
        y = mg.group(1)
    else:
        mg = re.search(r"\((\d{4})[a-z]?\)", body)
        if mg:
            y = mg.group(1)
        else:
            mg = re.search(r"[.\s](\d{4})[a-z]?;\s*\d", body)
            if mg:
                y = mg.group(1)
            else:
                mg = re.search(r";\s*(\d{4})[a-z]?\s*\.\s*$", body)
                if mg:
                    y = mg.group(1)
    vol = pg = None
    mg = re.search(r";\s*(\d+)\((\d+)\)\s*:\s*(\d+)[-–]", body)
    if mg:
        vol, pg = mg.group(1), mg.group(3)
    else:
        mg = re.search(r"\s(\d+),\s*(\d+)[-–]{1,2}(\d+)", body)
        if mg:
            vol, pg = mg.group(1), mg.group(2)
        else:
            mg = re.search(r";\s*(\d+)\s*:\s*(\d+)", body)
            if mg:
                vol, pg = mg.group(1), mg.group(2)
    return last, y, vol, pg


en, en_order = parse(os.path.join(E, "main.bbl"))
cn_b, _ = parse(os.path.join(CN, "main_Chinese.tex"))
cj, cj_order = parse(os.path.join(CN, "main_CJTER.tex"))

fails = 0
print("=" * 90)
print("1. 英文 main.bbl vs 中文 main_Chinese 键集合")
print("=" * 90)
only_en = sorted(set(en) - set(cn_b))     # 待同步 (不算失败)
only_cn = sorted(set(cn_b) - set(en))     # 中文多了英文没有的 -> 失败
print("  英文 %d 条, 中文 %d 条" % (len(en), len(cn_b)))
print("  仅英文有 (待同步到中文): %s" % (only_en or "无"))
print("  仅中文有 (不允许): %s" % (only_cn or "无"))
if only_cn:
    fails += 1

print()
print("=" * 90)
print("2/3. main_CJTER (%d 条) 与英文按 首作者姓+年份 匹配" % len(cj))
print("=" * 90)
en_idx = {}
for k, v in en.items():
    la, y, vo, pg = fields(v)
    en_idx.setdefault((la, y), []).append((k, vo, pg))
mapped, orphan, mismatch = [], [], []
for k in cj_order:
    la, y, vo, pg = fields(cj[k])
    cand = en_idx.get((la, y), [])
    if not cand:
        orphan.append((k, la, y))
        continue
    ek, evo, epg = cand[0]
    bad = []
    if evo and vo and evo != vo:
        bad.append("卷 %s->%s" % (evo, vo))
    if epg and pg and epg != pg:
        bad.append("页 %s->%s" % (epg, pg))
    if bad:
        mismatch.append((k, ek, bad))
    mapped.append((k, ek))

for k, ek in mapped:
    print("  [OK ] %-22s -> %-26s" % (k, ek))
print()
print("  未匹配到英文条目的 CJTER 条目 (%d):" % len(orphan))
for k, la, y in orphan:
    print("      %-22s 姓=%-16s 年=%s" % (k, la, y))
    print("         %s" % cj[k][:130])
print()
if mismatch:
    print("  卷/页 不一致 (%d):" % len(mismatch))
    for k, ek, bad in mismatch:
        print("      %-22s vs %-26s %s" % (k, ek, "; ".join(bad)))
else:
    print("  卷/页 不一致: 无")

print()
print("=" * 90)
print("汇总")
print("=" * 90)
print("  键集合: 待同步 %d 条 (英文有中文无), 越界 %d 条 (中文有英文无)"
      % (len(only_en), len(only_cn)))
print("  CJTER 未匹配条目: %d" % len(orphan))
print("  卷/页 不一致    : %d" % len(mismatch))
if only_en:
    print()
    print("  待同步清单 (需补入两份中文稿):")
    for k in only_en:
        print("     - %s" % k)
if orphan or mismatch or only_cn:
    fails += 1

json.dump({"only_en_pending_sync": only_en, "only_cn_forbidden": only_cn,
           "orphan": [o[0] for o in orphan],
           "mismatch": [[m[0], m[1], m[2]] for m in mismatch]},
          io.open(os.path.join(E, "..", "results", "bib_consistency.json"), "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
sys.exit(1 if fails else 0)
