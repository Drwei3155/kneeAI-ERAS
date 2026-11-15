# -*- coding: utf-8 -*-
"""
PDF-based word counting — ground truth for what the journal actually receives.

`pdftotext -layout` output includes the manuscript's own line numbers, which must
be stripped before counting; otherwise every line contributes a spurious "word".
This module is imported by submission_readiness.py.
"""
import re
import subprocess
import tempfile
from pathlib import Path

PDFTOTEXT = r"E:\muscle\ke9.0\MiKTeX\miktex\bin\x64\pdftotext.exe"


def pdf_text(pdf, first=None, last=None):
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as tf:
        out = Path(tf.name)
    cmd = [PDFTOTEXT, "-layout"]
    if first:
        cmd += ["-f", str(first)]
    if last:
        cmd += ["-l", str(last)]
    cmd += [str(pdf), str(out)]
    subprocess.run(cmd, capture_output=True, timeout=180)
    try:
        t = out.read_text(encoding="utf-8", errors="replace")
    finally:
        out.unlink(missing_ok=True)
    return t


def strip_line_numbers(t):
    """Remove the manuscript's marginal line numbers (standalone integers)."""
    t = re.sub(r"(?m)^\s*\d{1,4}\s+", " ", t)      # line-leading
    t = re.sub(r"(?m)\s+\d{1,4}\s*$", " ", t)      # line-trailing
    return t


def words(t):
    t = strip_line_numbers(t)
    # page footers / running heads
    t = re.sub(r"(?m)^\s*\d{1,3}\s*$", " ", t)
    t = re.sub(r"(?m)^\s*Liu Xiaowei et al\.\s*$", " ", t)
    t = re.sub(r"(?m)^\s*Frontiers in Bioengineering and Biotechnology\s*$", " ", t)
    return [w for w in re.split(r"\s+", t) if re.search(r"[A-Za-z]", w)]


def section(t, start_pat, end_pat):
    m1 = re.search(start_pat, t, re.I)
    if not m1:
        return None
    rest = t[m1.end():]
    m2 = re.search(end_pat, rest, re.I)
    return rest[:m2.start()] if m2 else rest


def report(pdf, verbose=True):
    """Return dict with abstract / body / reference word counts."""
    t = pdf_text(pdf)
    res = {}

    abs_body = section(t, r"\bABSTRACT\b", r"\bKeywords\s*:")
    if abs_body is None:
        abs_body = section(t, r"\bABSTRACT\b", r"\b1\s+INTRODUCTION\b")
    res["abstract_words"] = len(words(abs_body)) if abs_body else None

    kw = section(t, r"\bKeywords\s*:", r"\b1\s+INTRODUCTION\b")
    res["keywords_words"] = len(words(kw)) if kw else None

    body = section(t, r"\b1\s+INTRODUCTION\b", r"\b(?:REFERENCES|Conflict of Interest|"
                                             r"Author Contributions|Funding|Acknowledg)\b")
    res["body_words"] = len(words(body)) if body else None

    back = section(t, r"\b(?:REFERENCES|References)\b", r"\bZZZNEVER\b")
    res["backmatter_words"] = len(words(back)) if back else None

    res["total_words"] = len(words(t))

    if verbose:
        for k, v in res.items():
            print("    %-20s %s" % (k, v))
    return res


if __name__ == "__main__":
    import sys
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\manuscript_frontiers\main.pdf")
    print("PDF:", p)
    report(p)
