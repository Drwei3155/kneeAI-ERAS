#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
screen_camargo_splits.py — 只读头部，判断每个 split 的活动类型

b3d 布局：int64 headerSize，随后 headerSize 字节的 SubjectOnDiskHeader。
所以只需流式解码开头一小段（压缩后约 1–2 MB）即可读出：
  * 受试者人体测量（性别/身高/体重/年龄）
  * 每个 trial 的名称、trial_type、帧数

用法：
  python screen_camargo_splits.py AB09 AB10 AB11 AB12
输出：reference_audit/data/camargo2021_split_screen.csv
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import io
import struct
import sys
import threading
import time
import urllib.request
import zlib
from pathlib import Path

URL = "http://archive.simtk.org/addbiomechanics/addbiomechanics.zip"
UA = "kneeAI-ERAS/1.0"
ARCHIVE_SIZE = 417665422113
COHORT = "Camargo2021_Formatted_No_Arm"
TMP = Path(r"E:\muscle\ke9.0\_header_probe")
OUT = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments\reference_audit\data")
EXP = Path(r"E:\muscle\ke9.0\kneeAI-ERAS\experiments")
TMP.mkdir(exist_ok=True)
sys.path.insert(0, str(EXP))

LOCK = threading.Lock()


def http_range(start, end, tries=4):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(URL, headers={
                "User-Agent": UA, "Range": "bytes=%d-%d" % (start, end)})
            return urllib.request.urlopen(req, timeout=180)
        except Exception as exc:
            last = exc
            time.sleep(2 * (k + 1))
    raise last


def fetch_bytes(a, b):
    with http_range(a, b) as r:
        return r.read()


def central_directory():
    tail = fetch_bytes(ARCHIVE_SIZE - 65536, ARCHIVE_SIZE - 1)
    loc = tail.rfind(b"PK\x06\x07")
    z64 = struct.unpack("<Q", tail[loc + 8:loc + 16])[0]
    z = fetch_bytes(z64, z64 + 55)
    (_, _, _, _, _, _, _, n, cds, cdo) = struct.unpack("<IQHHIIQQQQ", z[:56])
    cd = fetch_bytes(cdo, cdo + cds - 1)
    out, i = [], 0
    while i < len(cd) - 4:
        if cd[i:i + 4] != b"PK\x01\x02":
            i += 1; continue
        (_, _, _, _, method, _, _, _, csize, usize,
         fnlen, extralen, clen, _, _, _, lho) = struct.unpack(
            "<IHHHHHHIIIHHHHHII", cd[i:i + 46])
        name = cd[i + 46:i + 46 + fnlen].decode("utf-8", "replace")
        extra = cd[i + 46 + fnlen:i + 46 + fnlen + extralen]
        if csize == 0xFFFFFFFF or usize == 0xFFFFFFFF or lho == 0xFFFFFFFF:
            j = 0
            while j < len(extra) - 4:
                hid, hl = struct.unpack("<HH", extra[j:j + 4])
                if hid == 0x0001:
                    k = j + 4
                    if usize == 0xFFFFFFFF: usize = struct.unpack("<Q", extra[k:k+8])[0]; k += 8
                    if csize == 0xFFFFFFFF: csize = struct.unpack("<Q", extra[k:k+8])[0]; k += 8
                    if lho == 0xFFFFFFFF:   lho   = struct.unpack("<Q", extra[k:k+8])[0]; k += 8
                    break
                j += 4 + hl
        out.append(dict(name=name, method=method, csize=csize, usize=usize, lho=lho))
        i += 46 + fnlen + extralen + clen
    return out


def grab_header_bytes(member, want_min=1 << 20):
    """流式解码，取到足够的头部字节就停。返回已解压的前缀。"""
    lh = fetch_bytes(member["lho"], member["lho"] + 29)
    (_, _, _, lmethod, _, _, _, _, _, fnlen, extralen) = struct.unpack("<IHHHHHIIIHH", lh[:30])
    ds = member["lho"] + 30 + fnlen + extralen

    needed = want_min
    out = bytearray()
    dec = zlib.decompressobj(-15) if lmethod == 8 else None
    with http_range(ds, ds + member["csize"] - 1) as r:
        remaining = member["csize"]
        while remaining > 0 and len(out) < needed:
            buf = r.read(512 * 1024)
            if not buf:
                break
            remaining -= len(buf)
            chunk = dec.decompress(buf) if dec else buf
            if chunk:
                out.extend(chunk)
                if len(out) >= 8 and needed == want_min:
                    hsize = struct.unpack("<q", bytes(out[:8]))[0]
                    if 0 < hsize < 200 * 1024 * 1024:
                        needed = hsize + 8
    return bytes(out), needed


def screen(member, subj, split):
    try:
        prefix, needed = grab_header_bytes(member)
        if len(prefix) < needed:
            return dict(subject=subj, split=split, status="SHORT %d/%d" % (len(prefix), needed))
        f = TMP / ("%s_%s.b3d" % (subj, split))
        f.write_bytes(prefix[:needed])
        import read_b3d_header as R
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            R.summarize(str(f))
        txt = buf.getvalue()
        f.unlink(missing_ok=True)

        def pick(pat):
            import re
            m = re.search(pat, txt)
            return m.group(1).strip() if m else ""

        sex = pick(r"biological_sex\s*:\s*'?([^'\n]+)")
        h = pick(r"height_m\s*:\s*([\d.]+)")
        m_ = pick(r"mass_kg\s*:\s*([\d.]+)")
        age = pick(r"age_years\s*:\s*(\d+)")
        ntr = pick(r"trial 总数\s*:\s*(\d+)")
        nfr = pick(r"总帧数\s*:\s*(\d+)")
        # trial 名称与 trial_type
        rows = []
        for line in txt.splitlines():
            parts = line.split()
            # trial 行: <name> <trial_type> <feature> <frames> <tags>
            if len(parts) >= 5 and "_" in parts[0] and parts[-2].isdigit():
                rows.append(parts)
        ttypes = {}
        for r_ in rows:
            tt = r_[1] if len(r_) > 1 else "?"
            ttypes[tt] = ttypes.get(tt, 0) + 1
        prefixes = {}
        for r_ in rows:
            pre_ = r_[0].rsplit("_", 2)[0]
            prefixes[pre_] = prefixes.get(pre_, 0) + 1
        names = ";".join("%s=%d" % kv for kv in sorted(prefixes.items(), key=lambda x: -x[1])[:6])
        return dict(subject=subj, split=split, status="OK",
                    sex=sex, height=h, mass=m_, age=age,
                    n_trials=ntr, n_frames=nfr,
                    trial_types=";".join("%s=%d" % kv for kv in ttypes.items()),
                    sample_trials=names, raw_len=len(txt))
    except Exception as exc:
        return dict(subject=subj, split=split, status="ERR %r" % (exc,))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("subjects", nargs="+")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()

    print("reading central directory ...", flush=True)
    ents = [e for e in central_directory()
            if COHORT in e["name"] and e["name"].lower().endswith(".b3d")]
    by_subj = {}
    for e in ents:
        s = e["name"].split("/")[-2].split("_split")[0]
        by_subj.setdefault(s, []).append(e)

    todo = []
    for s in a.subjects:
        if s not in by_subj:
            print("!! unknown subject", s, flush=True); continue
        for e in sorted(by_subj[s], key=lambda x: x["name"]):
            fn = e["name"].split("/")[-1]
            sp = int(fn.split("_split")[1].split(".")[0]) if "_split" in fn else -1
            todo.append((s, sp, e))
    print("%d splits to screen" % len(todo), flush=True)

    results = []
    lock = threading.Lock()
    idx = [0]

    def worker(item):
        s, sp, e = item
        r = screen(e, s, sp)
        with lock:
            results.append(r)
            idx[0] += 1
            print("[%d/%d] %s split%s  %s" % (idx[0], len(todo), s, sp, r.get("status", "")),
                  flush=True)

    threads = []
    for item in todo:
        t = threading.Thread(target=worker, args=(item,))
        t.start()
        threads.append(t)
        while len([x for x in threads if x.is_alive()]) >= a.workers:
            time.sleep(0.2)
    for t in threads:
        t.join()

    results.sort(key=lambda r: (r["subject"], r["split"]))
    OUT.mkdir(parents=True, exist_ok=True)
    keys = ["subject", "split", "status", "sex", "height", "mass", "age",
            "n_trials", "n_frames", "trial_types", "sample_trials"]
    with open(OUT / "camargo2021_split_screen.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(results)
    print("\nwrote", OUT / "camargo2021_split_screen.csv")


if __name__ == "__main__":
    main()
