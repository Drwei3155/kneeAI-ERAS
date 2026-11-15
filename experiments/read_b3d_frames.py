#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
read_b3d_frames.py — 纯 Python 读取 b3d 帧数据 (无需 nimblephysics)
================================================================================
用途: 从 b3d 中取出 GRF 等帧级数据, 用于独立复核本文的 GRF 对照结果。

布局 (据 nimblephysics dart/biomechanics/SubjectOnDisk.cpp):
    int64  headerSize
    char[headerSize]         SubjectOnDiskHeader (proto3)
    <frames>                 每 trial: [sensor frame][pass0 frame][pass1 frame]...
    某 trial 的 stride = sensorFrameSize + nPasses(trial) * processingPassFrameSize
    某 trial 起始偏移   = dataSectionStart + Σ_{i<trial} (length(i) * stride(i))

两份内部消息 (dart/proto/SubjectOnDisk.proto):
    SubjectOnDiskSensorFrame     : custom_values(1), marker_obs(2), acc_obs(3),
                                   gyro_obs(4), emg_obs(5), exo_obs(6),
                                   raw_force_plate_cop(7), raw_force_plate_torque(8),
                                   raw_force_plate_force(9)
    SubjectOnDiskProcessingPassFrame: pos(1), vel(2), acc(3), tau(4),
                                   ground_contact_wrench(5),
                                   ground_contact_center_of_pressure(6),
                                   ground_contact_torque(7), ground_contact_force(8),
                                   com_pos(9), com_vel(10), com_acc(11), ...
"""
import io, os, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from read_b3d_header import (read_header, parse_message, f_int, f_str, f_double,
                             f_repeated_int, f_submsgs, WIRE_LEN, WIRE_I64)

# 不依赖 numpy
def _unpack_doubles(b):
    n = len(b) // 8
    return list(struct.unpack("<%dd" % n, b[:n * 8]))


def packed_doubles(msg, field):
    """repeated double 在 proto3 中默认 packed -> 单个 length-delimited"""
    out = []
    for wt, v in msg.get(field, []):
        if wt == WIRE_LEN:
            out.extend(_unpack_doubles(v))
        elif wt == WIRE_I64:
            out.append(struct.unpack("<d", struct.pack("<q", v))[0])
    return out


class B3D:
    def __init__(self, path):
        self.path = path
        self.msg, self.header_size = read_header(path)
        self.sensor_frame_size = f_int(self.msg, 3) or 0
        self.pass_frame_size = f_int(self.msg, 4) or 0
        self.data_start = 8 + self.header_size
        self.trial_headers = f_submsgs(self.msg, 9)
        self.n_trials = len(self.trial_headers)
        self._fh = open(path, "rb")
        # 预算每个 trial 的 (offset, length, n_passes, stride)
        self._plan = []
        off = self.data_start
        for th in self.trial_headers:
            ln = f_int(th, 3) or 0
            npass = len(f_submsgs(th, 5))
            stride = self.sensor_frame_size + npass * self.pass_frame_size
            self._plan.append(dict(offset=off, length=ln, n_passes=npass,
                                   stride=stride, name=f_str(th, 1)))
            off += ln * stride

    def close(self):
        try:
            self._fh.close()
        except Exception:
            pass

    def trial_name(self, t):
        return self._plan[t]["name"]

    def trial_length(self, t):
        return self._plan[t]["length"]

    def read_pass_frame(self, trial, frame, pass_no=0):
        """返回 SubjectOnDiskProcessingPassFrame 解析后的 dict"""
        p = self._plan[trial]
        if not (0 <= frame < p["length"]):
            raise IndexError("frame 越界")
        if pass_no >= p["n_passes"]:
            raise IndexError("pass 越界")
        off = (p["offset"] + frame * p["stride"]
               + self.sensor_frame_size + pass_no * self.pass_frame_size)
        self._fh.seek(off)
        buf = self._fh.read(self.pass_frame_size)
        if len(buf) != self.pass_frame_size:
            raise IOError("帧读取不完整")
        return parse_message(buf)

    def read_sensor_frame(self, trial, frame):
        p = self._plan[trial]
        off = p["offset"] + frame * p["stride"]
        self._fh.seek(off)
        buf = self._fh.read(self.sensor_frame_size)
        if len(buf) != self.sensor_frame_size:
            raise IOError("帧读取不完整")
        return parse_message(buf)

    def ground_contact_force(self, trial, frame, pass_no=0):
        """该帧各接触体的地面反作用力 (展平后的列表; 每 3 个一组)"""
        m = self.read_pass_frame(trial, frame, pass_no)
        return packed_doubles(m, 8)

    def vertical_grf(self, trial, frame, pass_no=0):
        """双足垂直分量求和 (AddBiomechanics 中 Y 为垂直轴)"""
        f = self.ground_contact_force(trial, frame, pass_no)
        return sum(f[i + 1] for i in range(0, len(f) - 2, 3))


def summarize(path):
    d = B3D(path)
    print("=" * 92)
    print(os.path.basename(path))
    print("=" * 92)
    print("  headerSize             = %d" % d.header_size)
    print("  sensorFrameSize        = %d" % d.sensor_frame_size)
    print("  passFrameSize          = %d" % d.pass_frame_size)
    print("  dataSectionStart       = %d" % d.data_start)
    print("  trials                 = %d" % d.n_trials)
    filesize = os.path.getsize(path)
    # 用最后一个 trial 的规划验证总体布局是否自洽
    last = d._plan[-1]
    predicted_end = last["offset"] + last["length"] * last["stride"]
    print("  文件实际大小           = %d" % filesize)
    print("  按布局推算的数据末尾   = %d" % predicted_end)
    print("  布局自洽               = %s  (差 %d 字节)"
          % (predicted_end <= filesize, filesize - predicted_end))

    print("\n  --- 前 3 个 trial 的元数据 ---")
    for t in range(min(3, d.n_trials)):
        p = d._plan[t]
        print("   T%d  %-34s 帧数 %-6d passes %d  stride %d"
              % (t, (p["name"] or "?")[:33], p["length"], p["n_passes"], p["stride"]))

    print("\n  --- 实测前 3 个 trial 的垂直 GRF (双足求和, N) ---")
    for t in range(min(3, d.n_trials)):
        ln = d._plan[t]["length"]
        try:
            vals = [d.vertical_grf(t, f) for f in range(min(ln, 200))]
        except Exception as e:
            print("   T%d 读取失败: %s" % (t, e))
            continue
        nz = [v for v in vals if abs(v) > 1e-9]
        print("   T%-3d 帧数 %-5d 垂直GRF: 最小 %9.2f  最大 %9.2f  非零帧 %d/%d"
              % (t, ln, min(vals) if vals else 0, max(vals) if vals else 0, len(nz), len(vals)))
    d.close()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for p in sys.argv[1:]:
        try:
            summarize(p)
            print()
        except Exception as e:
            import traceback
            print("!! %s 失败: %s" % (p, e))
            traceback.print_exc()
