#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
read_b3d_header.py — 仅解析 AddBiomechanics b3d 文件的 protobuf 头部
================================================================================
用途: 独立核对此前无法验证的三项:
  (1) 受试者人体测量参数 (biological_sex / height_m / mass_kg / age_years)
  (2) 活动标签 (trial_type / detected_trial_feature / trial_tag / name)
  (3) missing_GRF_reason 的构成 (用于核对 AB06 与 AB07 的过滤是否一致)

文件布局 (据 nimblephysics dart/biomechanics/SubjectOnDisk.cpp):
    int64  headerSize          <- 前 8 字节
    char[headerSize]  header   <- proto3 序列化的 SubjectOnDiskHeader
    ... 帧数据 (不解析)

本脚本不依赖 nimblephysics, 直接按 proto3 wire format 解码。
"""
import io, os, struct, sys

# ── proto3 wire format ───────────────────────────────────────────────────────
WIRE_VARINT = 0
WIRE_I64 = 1
WIRE_LEN = 2
WIRE_I32 = 5


def read_varint(buf, i):
    result = 0
    shift = 0
    while True:
        b = buf[i]
        i += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            break
        shift += 7
    return result, i


def parse_message(buf):
    """返回 {field_number: [(wire_type, value), ...]}; value 为 int / bytes"""
    out = {}
    i = 0
    n = len(buf)
    while i < n:
        try:
            tag, i = read_varint(buf, i)
        except IndexError:
            break
        fnum = tag >> 3
        wtype = tag & 7
        if fnum == 0:
            break
        if wtype == WIRE_VARINT:
            v, i = read_varint(buf, i)
        elif wtype == WIRE_I64:
            v = struct.unpack_from("<q", buf, i)[0]; i += 8
        elif wtype == WIRE_LEN:
            ln, i = read_varint(buf, i)
            v = buf[i:i + ln]; i += ln
        elif wtype == WIRE_I32:
            v = struct.unpack_from("<i", buf, i)[0]; i += 4
        else:
            break
        out.setdefault(fnum, []).append((wtype, v))
    return out


def f_str(msg, num):
    for wt, v in msg.get(num, []):
        if wt == WIRE_LEN:
            try:
                return v.decode("utf-8")
            except UnicodeDecodeError:
                return None
    return None


def f_int(msg, num):
    for wt, v in msg.get(num, []):
        if wt == WIRE_VARINT:
            return v
        if wt == WIRE_I64:
            return v
    return None


def f_double(msg, num):
    for wt, v in msg.get(num, []):
        if wt == WIRE_I64:
            return struct.unpack("<d", struct.pack("<q", v))[0]
    return None


def f_repeated_str(msg, num):
    return [v.decode("utf-8", "replace") for wt, v in msg.get(num, []) if wt == WIRE_LEN]


def f_repeated_int(msg, num):
    return [v for wt, v in msg.get(num, []) if wt == WIRE_VARINT]


def f_submsgs(msg, num):
    return [parse_message(v) for wt, v in msg.get(num, []) if wt == WIRE_LEN]


TRIAL_TYPE = {0: "treadmill", 1: "overground", 2: "staticTrial", 3: "other"}
DETECTED = {0: "walking", 1: "running", 2: "unevenTerrain", 3: "flatTerrain"}
DATA_QUALITY = {0: "pilotData", 1: "experimentalData", 2: "internetData"}
MISSING_GRF = {
    0: "notMissingGRF", 1: "measuredGrfZeroWhenAccelerationNonZero",
    2: "unmeasuredExternalForceDetected", 3: "torqueDiscrepancy", 4: "forceDiscrepancy",
    5: "notOverForcePlate", 6: "missingImpact", 7: "missingBlip", 8: "shiftGRF",
    9: "interpolatedClippedGRF", 10: "manualReview", 11: "footContactDetectedButNoForce",
    12: "tooHighMarkerRMS", 13: "hasInputOutliers", 14: "hasNoForcePlateData",
    15: "velocitiesStillTooHighAfterFiltering", 16: "copOutsideConvexFootError",
    17: "zeroForceFrame", 18: "extendedToNearestPeakForce",
}


def read_header(path):
    with open(path, "rb") as fh:
        raw = fh.read(8)
        if len(raw) < 8:
            raise ValueError("文件过短")
        (hsize,) = struct.unpack("<q", raw)
        if hsize <= 0 or hsize > 500 * 1024 * 1024:
            raise ValueError("headerSize 异常: %r (前8字节=%s)" % (hsize, raw.hex()))
        hdr = fh.read(hsize)
        if len(hdr) != hsize:
            raise ValueError("头部读取不完整: %d/%d" % (len(hdr), hsize))
    return parse_message(hdr), hsize


def summarize(path, want_trials=True):
    msg, hsize = read_header(path)
    sex = f_str(msg, 13)
    height = f_double(msg, 14)
    mass = f_double(msg, 15)
    age = f_int(msg, 16)
    dq = f_int(msg, 25)
    ver = f_int(msg, 10)
    href = f_str(msg, 11)
    notes = f_str(msg, 12)
    subj_tags = f_repeated_str(msg, 23)
    ntrials = f_int(msg, 2)
    ndofs = f_int(msg, 1)
    headers = f_submsgs(msg, 9)

    print("=" * 88)
    print(os.path.basename(path), "  (header %d bytes)" % hsize)
    print("=" * 88)
    print("  格式版本 version      : %s" % ver)
    print("  num_dofs              : %s" % ndofs)
    print("  num_trials (声明)     : %s   实际 trial_header 数: %d" % (ntrials, len(headers)))
    print("  --- 受试者人体测量 (SubjectOnDiskHeader 字段 13-16) ---")
    print("  biological_sex        : %r" % sex)
    print("  height_m              : %r" % height)
    print("  mass_kg               : %r" % mass)
    print("  age_years             : %r" % age)
    print("  data_quality          : %s" % DATA_QUALITY.get(dq, dq))
    print("  subject_tag           : %s" % (subj_tags or "无"))
    if href:
        print("  href                  : %s" % href[:110])
    if notes:
        print("  notes                 : %s" % notes[:110])

    if not want_trials or not headers:
        return

    print("\n  --- 各 trial 的活动属性 (前 40 个) ---")
    print("  %-34s %-11s %-22s %-7s %s" % ("name", "trial_type", "detected_feature", "frames", "tags"))
    import collections
    tt_all, det_all, tag_all = collections.Counter(), collections.Counter(), collections.Counter()
    total_frames = 0
    miss_all = collections.Counter()
    for h in headers:
        nm = (f_str(h, 1) or "?")[:33]
        tt = f_int(h, 17)
        det = [DETECTED.get(d, str(d)) for d in f_repeated_int(h, 18)]
        tags = f_repeated_str(h, 6)
        ln = f_int(h, 3) or 0
        total_frames += ln
        tt_all[TRIAL_TYPE.get(tt, tt)] += 1
        for d in det:
            det_all[d] += 1
        for tg in tags:
            tag_all[tg] += 1
        for r in f_repeated_int(h, 2):
            miss_all[MISSING_GRF.get(r, str(r))] += 1
    for h in headers[:40]:
        nm = (f_str(h, 1) or "?")[:33]
        tt = f_int(h, 17)
        det = [DETECTED.get(d, str(d)) for d in f_repeated_int(h, 18)]
        tags = f_repeated_str(h, 6)
        print("  %-34s %-11s %-22s %-7s %s" % (
            nm, TRIAL_TYPE.get(tt, tt), ",".join(det) or "-", f_int(h, 3) or 0,
            ",".join(tags) or "-"))
    if len(headers) > 40:
        print("  ... 其余 %d 个 trial 略" % (len(headers) - 40))

    print("\n  --- 汇总 ---")
    print("  trial 总数      : %d" % len(headers))
    print("  总帧数          : %d" % total_frames)
    print("  trial_type 分布 : %s" % dict(tt_all))
    print("  detected_feature: %s" % dict(det_all))
    print("  trial_tag 分布  : %s" % (dict(tag_all) or "无标签"))
    tot_miss = sum(miss_all.values())
    print("  missing_GRF 帧数: 总 %d" % tot_miss)
    for k, v in miss_all.most_common():
        print("      %-42s %8d  (%.2f%%)" % (k, v, 100.0 * v / max(1, total_frames)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for p in sys.argv[1:]:
        try:
            summarize(p)
            print()
        except Exception as e:
            print("!! %s 解析失败: %s\n" % (p, e))
