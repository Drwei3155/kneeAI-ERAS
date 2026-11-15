"""
thread_base.py — 分析线程基类

提供 QThread 基类，统一信号定义、错误处理和停止模式。
所有分析线程继承此类以减少样板代码。
"""

import traceback
from PySide6.QtCore import QThread, Signal


class BaseAnalysisThread(QThread):
    """分析线程基类。

    子类只需实现 _run_inner() 方法：
        def _run_inner(self):
            # 业务逻辑在这里
            self.progress.emit(50)
            self.log.emit("处理中...")
            self.finished.emit({"result": ...})
    """

    progress = Signal(int)
    log = Signal(str)
    finished = Signal(dict)

    def __init__(self):
        super().__init__()
        self._running = True

    def run(self):
        try:
            self._run_inner()
        except Exception as e:
            self.log.emit(f"❌ 线程异常：{e}")
            self.log.emit(traceback.format_exc())
            self.finished.emit({"error": str(e)})

    def _run_inner(self):
        """子类实现此方法。"""
        raise NotImplementedError

    def stop(self):
        """请求线程停止。子类的 _run_inner 应定期检查 self._running。"""
        self._running = False
