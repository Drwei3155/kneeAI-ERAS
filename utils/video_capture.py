"""
video_capture.py — 视频捕获辅助

封装 cv2.VideoCapture 的打开/读取/释放模式，提供上下文管理器和帧迭代器。
"""

import cv2
from typing import Optional, Generator, Tuple
import numpy as np


class VideoReader:
    """cv2.VideoCapture 的上下文管理器封装。

    使用方式：
        with VideoReader(path) as reader:
            for frame in reader.iter_frames():
                process(frame)
    """

    def __init__(self, path: str):
        self.path = path
        self.cap: Optional[cv2.VideoCapture] = None

    def __enter__(self):
        self.cap = cv2.VideoCapture(self.path)
        if not self.cap or not self.cap.isOpened():
            raise IOError(f"无法打开视频文件：{self.path}")
        return self

    def __exit__(self, *args):
        if self.cap:
            self.cap.release()
            self.cap = None

    @property
    def fps(self) -> float:
        if self.cap is None:
            return 30.0
        return self.cap.get(cv2.CAP_PROP_FPS) or 30.0

    @property
    def total_frames(self) -> int:
        if self.cap is None:
            return 0
        return max(1, int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)))

    def iter_frames(self) -> Generator[Tuple[int, np.ndarray], None, None]:
        """逐帧读取，产生 (index, frame) 元组。"""
        idx = 0
        while self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if not ret:
                break
            yield idx, frame
            idx += 1
