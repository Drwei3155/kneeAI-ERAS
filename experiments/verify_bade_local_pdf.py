# -*- coding: utf-8 -*-
"""
Verify the Bade 2010 figures against the LOCAL publisher PDF (not the PMC XML).

This closes the blind spot of the earlier check: the PMC plain-text extraction
cannot see numbers that live inside figures. The local PDF is searched both as
laid-out text and, if the figure labels are vector text, those come through too.
"""
import re
import subprocess
import tempfile
from pathlib import Path

REF = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\paper-references")
PDFTOTEXT = r"E:\muscle\ke9.0\MiKTeX\miktex\bin\x64\pdftotext.exe"

cands = [p for p in REF.glob("*.pdf") if "outcomes before and after total knee" in p.name.lower()]
print("matched PDF(s):")
for c in cands:
    print("   %s  (%.2f MB)" % (c.name, c.stat().st_size / 1e6))
if not cands:
    raise SystemExit("!! not found")

pdf = cands[0]

# raw layout + raw stream (no -layout can surface figure text differently)
for mode in ("-layout", "-raw"):
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tf:
        out = Path(tf.name)
    subprocess.run([PDFTOTEXT, mode, str(pdf), str(out)], capture_output=True, timeout=180)
    txt = out.read_text(encoding="utf-8", errors="replace")
    out.unlink(missing_ok=True)

    print()
    print("=" * 100)
    print("MODE %s — %d chars" % (mode, len(txt)))
    print("=" * 100)

    flat = re.sub(r"\s+", " ", txt)

    print("\n-- every percentage in the document --")
    pcts = sorted(set(re.findall(r"\d+(?:\.\d+)?\s?%", flat)))
    print("   ", ", ".join(pcts))

    print("\n-- targeted lookups --")
    for v in ["43", "56", "44", "55.9", "20.0", "80"]:
        forms = [v + "%", v + " %", v + "\\%", v + "-percent", v + " percent"]
        got = {f: flat.count(f) for f in forms if flat.count(f)}
        print("   %-6s -> %s" % (v, got or "NOT PRESENT as a percentage"))

    print("\n-- context for 43 (any occurrence) --")
    for m in list(re.finditer(r"(?<![\d.])43(?![\d])", flat))[:14]:
        print("   ...", flat[max(0, m.start() - 90):m.start() + 70].strip()[:170])

    if mode == "-layout":
        print("\n-- the 1-month / 3-month results sentences --")
        for pat in [r"[^.]{0,80}(?:decreased in quadriceps torque|decreased quadriceps strength)[^.]{0,120}\.",
                    r"[^.]{0,60}recovered to preoperative levels[^.]{0,120}\.",
                    r"[^.]{0,80}(?:deficit|lower than|compared to healthy adults)[^.]{0,140}\."]:
            for h in re.findall(pat, flat, re.I)[:4]:
                print("   *", h.strip()[:260])
