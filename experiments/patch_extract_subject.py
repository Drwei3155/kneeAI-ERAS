# -*- coding: utf-8 -*-
"""Make extract_all_ab06_trials.py work for any subject: add --subject, use it in the glob."""
import re
from pathlib import Path

p = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\extract_all_ab06_trials.py")
raw = p.read_bytes()
for enc in ("utf-8", "gbk", "gb18030", "latin-1"):
    try:
        src = raw.decode(enc)
        print("decoded as", enc)
        break
    except Exception:
        continue

changed = 0

# 1. add --subject right after --b3d_dir definition
old_arg = 'parser.add_argument("--output_dir"'
new_arg = ('parser.add_argument("--subject", default="AB06",\n'
           '                     help="受试者前缀，例如 AB06 / AB09")\n'
           '    parser.add_argument("--output_dir"')
if "--subject" not in src:
    if src.count(old_arg) == 1:
        src = src.replace(old_arg, new_arg, 1)
        changed += 1
        print("  added --subject")

# 2. replace hardcoded globs
pairs = [
    ('b3d_dir.glob("AB06_split*.b3d")', 'b3d_dir.glob(f"{args.subject}_split*.b3d")'),
    ('b3d_dir.rglob("AB06_split*.b3d")', 'b3d_dir.rglob(f"{args.subject}_split*.b3d")'),
]
for a, b in pairs:
    n = src.count(a)
    if n:
        src = src.replace(a, b)
        changed += n
        print("  glob -> %s  (%d)" % (b, n))

# 3. default output dir should not be ab06-specific when --subject given (leave as is; caller passes it)

p.write_bytes(src.encode("utf-8"))
print("changed:", changed)
print("bytes %d -> %d (written as utf-8)" % (len(raw), len(src.encode("utf-8"))))
