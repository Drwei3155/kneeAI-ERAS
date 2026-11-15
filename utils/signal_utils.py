"""
signal_utils.py — 信号处理工具

Savitzky-Golay 滤波: Savitzky & Golay 1964 (DOI: 10.1021/ac60214a047)
"""


def savgol_window(fps: float, max_window: int = 21) -> int:
    """计算 savgol_filter 的窗口长度 (约1秒窗口, 保证奇数, ≥5帧)。

    根据帧率自动计算合适的窗口大小，保证为奇数且在合理范围内。
    """
    wl = min(int(fps / 2) * 2 + 1, max_window)
    return max(wl, 5)
