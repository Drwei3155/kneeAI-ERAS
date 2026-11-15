# -*- coding: utf-8 -*-
"""
Canonical re-emission of library.bib.

The previous tidy pass deleted comma-only lines and in doing so removed the
separators between fields, which is invalid BibTeX. This script parses each
entry into (name, raw brace-matched value) pairs and writes the file back out
with every field separated by a comma, so validity does not depend on how the
earlier edits happened to lay the text out.

Values are preserved byte-for-byte apart from leading/trailing whitespace and
the continuation indent of wrapped lines.
"""
import re
import sys
from pathlib import Path

BIB = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\references\library.bib")

# preferred field order; anything else is appended in its original order
ORDER = ["title", "author", "editor", "journal", "booktitle", "volume", "number",
         "pages", "year", "month", "edition", "publisher", "address", "school",
         "institution", "doi", "pmid", "isbn", "url", "note"]


def parse(text):
    entries = []
    for m in re.finditer(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", text):
        etype, key = m.group(1), m.group(2)
        i = m.end()
        depth = 1
        start = i
        while i < len(text) and depth:
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
            i += 1
        body = text[start:i - 1]

        fields = []
        j = 0
        while j < len(body):
            fm = re.compile(r"([A-Za-z][A-Za-z0-9_-]*)\s*=\s*").search(body, j)
            if not fm:
                break
            name = fm.group(1).lower()
            k = fm.end()
            if k < len(body) and body[k] == "{":
                d = 1
                k += 1
                vs = k
                while k < len(body) and d:
                    if body[k] == "{":
                        d += 1
                    elif body[k] == "}":
                        d -= 1
                    k += 1
                val = body[vs:k - 1]
                j = k
            else:
                comma = body.find(",", k)
                end = comma if comma != -1 else len(body)
                val = body[k:end].strip()
                j = end + 1 if comma != -1 else len(body)
            # normalise internal wrapping: continuation lines indent to 13 spaces
            val = val.strip()
            val = re.sub(r"\s*\r?\n\s*", "\n" + " " * 13, val)
            fields.append((name, val))
        entries.append((etype, key, fields))
    return entries


text = BIB.read_text(encoding="utf-8")
entries = parse(text)
print("parsed %d entries" % len(entries))

out = []
for etype, key, fields in entries:
    seen = {n for n, _ in fields}
    ordered = [(n, v) for n in ORDER for n2, v in fields if n2 == n]
    ordered += [(n, v) for n, v in fields if n not in ORDER]
    lines = ["@%s{%s," % (etype, key)]
    for idx, (n, v) in enumerate(ordered):
        tail = "," if idx < len(ordered) - 1 else ""
        lines.append("  %-8s= {%s}%s" % (n, v, tail))
    lines.append("}")
    out.append("\n".join(lines))

new = "\n\n".join(out) + "\n"
BIB.write_text(new, encoding="utf-8")

# ---------------------------------------------------------------- validation
keys = [k for _, k, _ in entries]
print("unique keys    : %d / %d" % (len(set(keys)), len(keys)))
print("brace balance  : %d" % (new.count("{") - new.count("}")))
bad = [k for _, k, f in entries if len(f) < 3]
print("entries with <3 fields: %s" % (bad or "none"))
missing_pmid = [k for _, k, f in entries if "pmid" not in {n for n, _ in f}]
print("entries without pmid  : %d %s" % (len(missing_pmid), missing_pmid))
missing_doi = [k for _, k, f in entries if "doi" not in {n for n, _ in f}]
print("entries without doi   : %d %s" % (len(missing_doi), missing_doi))
print("chars: %d -> %d" % (len(text), len(new)))

for k in ["liao2023epidemiology", "navandar2020aclbarriers", "magruder2026chairrise",
          "zajac1989muscle", "bland1986ba"]:
    for _, kk, f in entries:
        if kk == k:
            print("\n@entry{%s" % kk)
            for n, v in f:
                print("   %-8s = %s" % (n, v.replace("\n", "\n" + " " * 13)))
            print("}")
