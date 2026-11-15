#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fetch_camargo_subjects.py — 从 AddBiomechanics 的 417.7 GB 归档中精确取出指定受试者的 b3d

原理：zip 是顺序结构，中央目录（331 KB）在末尾。服务器支持 HTTP Range，
      因此可只读取某个成员的局部头 + 其压缩数据，单独 inflate，无需整包下载。

特性：
  * 流式解压（单文件可达 2 GB，不整块读入内存）
  * 断点续传：已存在且大小正确的文件直接跳过；下载中的文件写 .part
  * 失败重试 + 大小校验
  * 目标目录结构与本项目现有 AB06/AB07 一致

用法：
  python fetch_camargo_subjects.py AB09 AB10 AB11 AB12
  python fetch_camargo_subjects.py AB09 --splits 0 1        # 只取指定 split
"""
from __future__ import annotations

import argparse
import struct
import sys
import time
import urllib.request
import zlib
from pathlib import Path

URL = "http://archive.simtk.org/addbiomechanics/addbiomechanics.zip"
UA = "kneeAI-ERAS/1.0"
ARCHIVE_SIZE = 417665422113
COHORT = "Camargo2021_Formatted_No_Arm"
DEST_ROOT = Path(r"E:\muscle\ke9.0\open source data")
CHUNK = 4 * 1024 * 1024


def http_range(start: int, end: int, tries: int = 5):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(URL, headers={
                "User-Agent": UA, "Range": "bytes=%d-%d" % (start, end)})
            return urllib.request.urlopen(req, timeout=300)
        except Exception as exc:
            last = exc
            time.sleep(2 * (k + 1))
    raise last


def fetch_bytes(start: int, end: int) -> bytes:
    with http_range(start, end) as r:
        return r.read()


def central_directory():
    tail = fetch_bytes(ARCHIVE_SIZE - 65536, ARCHIVE_SIZE - 1)
    loc = tail.rfind(b"PK\x06\x07")
    z64 = struct.unpack("<Q", tail[loc + 8:loc + 16])[0]
    z = fetch_bytes(z64, z64 + 55)
    (_, _, _, _, _, _, _, n, cds, cdo) = struct.unpack("<IQHHIIQQQQ", z[:56])
    cd = fetch_bytes(cdo, cdo + cds - 1)
    out = []
    i = 0
    while i < len(cd) - 4:
        if cd[i:i + 4] != b"PK\x01\x02":
            i += 1
            continue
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
                    if usize == 0xFFFFFFFF:
                        usize = struct.unpack("<Q", extra[k:k + 8])[0]; k += 8
                    if csize == 0xFFFFFFFF:
                        csize = struct.unpack("<Q", extra[k:k + 8])[0]; k += 8
                    if lho == 0xFFFFFFFF:
                        lho = struct.unpack("<Q", extra[k:k + 8])[0]; k += 8
                    break
                j += 4 + hl
        out.append(dict(name=name, method=method, csize=csize, usize=usize, lho=lho))
        i += 46 + fnlen + extralen + clen
    return out


def download(member: dict, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size == member["usize"]:
        print("    skip (already present, %d bytes)" % member["usize"], flush=True)
        return True

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")

    lh = fetch_bytes(member["lho"], member["lho"] + 29)
    (_, _, _, lmethod, _, _, _, _, _, fnlen, extralen) = struct.unpack("<IHHHHHIIIHH", lh[:30])
    data_start = member["lho"] + 30 + fnlen + extralen

    print("    fetching %.1f MB (compressed %d B, method %d) ..."
          % (member["usize"] / 1e6, member["csize"], lmethod), flush=True)
    t0 = time.time()
    written = 0
    dec = zlib.decompressobj(-15) if lmethod == 8 else None
    with http_range(data_start, data_start + member["csize"] - 1) as r, \
            open(tmp, "wb") as fh:
        remaining = member["csize"]
        while remaining > 0:
            buf = r.read(min(CHUNK, remaining))
            if not buf:
                break
            remaining -= len(buf)
            out = dec.decompress(buf) if dec else buf
            if out:
                fh.write(out)
                written += len(out)
        if dec:
            tail = dec.flush()
            if tail:
                fh.write(tail)
                written += len(tail)
    dt = time.time() - t0
    if written != member["usize"]:
        tmp.unlink(missing_ok=True)
        print("    FAIL size mismatch: wrote %d, expected %d" % (written, member["usize"]),
              flush=True)
        return False
    tmp.replace(dest)
    print("    ok  %.1f MB in %.1fs (%.1f MB/s)"
          % (written / 1e6, dt, written / 1e6 / max(dt, 1e-6)), flush=True)
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("subjects", nargs="+")
    ap.add_argument("--splits", nargs="*", type=int, default=None,
                    help="only these split numbers (default: all)")
    a = ap.parse_args()

    print("reading central directory ...", flush=True)
    ents = [e for e in central_directory()
            if COHORT in e["name"] and e["name"].lower().endswith(".b3d")]
    by_subj = {}
    for e in ents:
        subj = e["name"].split("/")[-2].split("_split")[0]
        by_subj.setdefault(subj, []).append(e)
    print("cohort members: %d files / %d subjects" % (len(ents), len(by_subj)), flush=True)

    todo = []
    for s in a.subjects:
        if s not in by_subj:
            print("!! unknown subject %r (available: %s)"
                  % (s, ", ".join(sorted(by_subj))), flush=True)
            continue
        for e in sorted(by_subj[s], key=lambda x: x["name"]):
            fname = e["name"].split("/")[-1]
            if a.splits is not None:
                if "_split" not in fname:
                    continue
                n = int(fname.split("_split")[1].split(".")[0])
                if n not in a.splits:
                    continue
            todo.append((s, e, fname))

    total = sum(e["csize"] for _, e, _ in todo)
    print("\n%d file(s) queued, %.2f GB compressed\n" % (len(todo), total / 1e9), flush=True)

    ok = fail = 0
    for idx, (s, e, fname) in enumerate(todo, 1):
        dest = DEST_ROOT / s / fname
        print("[%d/%d] %s" % (idx, len(todo), dest), flush=True)
        if download(e, dest):
            ok += 1
        else:
            fail += 1
    print("\ndone: %d ok, %d failed" % (ok, fail), flush=True)
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
