# -*- coding: utf-8 -*-
"""Cosmetic normalisation of library.bib after the automated identifier insertions.

Two artefacts to remove:
  1. the inserted fields lost their indentation ('pages = {104},' at column 0)
  2. the insert produced a line containing only ',' before the new field
Field values are untouched; only leading whitespace, field-name padding and the
stray comma lines change. A brace-balance and entry-count check runs at the end.
"""
import re
from pathlib import Path

BIB = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\references\library.bib")
text = BIB.read_text(encoding="utf-8")
before = text

# 1. drop lines that are only a comma
text = re.sub(r"(?m)^[ \t]*,[ \t]*\r?\n", "", text)

# 2. re-indent and align any field line that starts at column 0
FIELD = re.compile(r"(?m)^(title|author|journal|booktitle|volume|number|pages|year|"
                   r"doi|pmid|publisher|address|edition|note|school|institution|"
                   r"month|url|isbn)\s*=\s*")


def align(m):
    return "  %-8s= " % m.group(1)


text = FIELD.sub(align, text)

# 3. collapse any accidental double blank line inside entries
text = re.sub(r"\n{3,}", "\n\n", text)

BIB.write_text(text, encoding="utf-8")

keys = re.findall(r"@\w+\{\s*([^,]+),", text)
print("changed        : %s" % (text != before))
print("entries        : %d  (unique %d)" % (len(keys), len(set(keys))))
print("brace balance  : %d" % (text.count("{") - text.count("}")))
print("stray-comma ln : %d" % len(re.findall(r"(?m)^[ \t]*,[ \t]*$", text)))
print("col-0 fields   : %d" % len(re.findall(r"(?m)^[a-z]+\s*=\s*\{", text)))
print("chars          : %d -> %d" % (len(before), len(text)))

for k in ["liao2023epidemiology", "navandar2020aclbarriers", "magruder2026chairrise"]:
    m = re.search(r"@\w+\{\s*" + re.escape(k) + r"\s*,", text)
    i = m.end()
    d = 1
    while d:
        if text[i] == "{":
            d += 1
        elif text[i] == "}":
            d -= 1
        i += 1
    print("\n" + text[m.start():i])
