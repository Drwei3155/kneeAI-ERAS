"""
logger.py — 日志配置

为项目提供统一的 logging 配置，支持文件和控制台输出。
Qt Signal 用于 UI 显示，logging 用于持久化记录。
"""

import logging
import sys
from pathlib import Path


_LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def setup_logger(
    name: str = "kneeAI",
    level: int = logging.INFO,
    log_file: str = "",
) -> logging.Logger:
    """配置并返回 logger 实例。

    参数：
        name: logger 名称
        level: 日志级别
        log_file: 日志文件路径（空则不写文件）

    返回：
        已配置的 logging.Logger
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # 避免重复添加 handler
    if logger.handlers:
        return logger

    formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)

    # 控制台 handler
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(level)
    console.setFormatter(formatter)
    logger.addHandler(console)

    # 文件 handler（可选）
    if log_file:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setLevel(level)
        fh.setFormatter(formatter)
        logger.addHandler(fh)

    return logger
