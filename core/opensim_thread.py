import os
import sys
import json
import subprocess
from PySide6.QtCore import Signal
from utils.thread_base import BaseAnalysisThread

# 使用当前运行环境的 Python 解释器
OPENSIM_PYTHON = sys.executable

# opensim_worker.py 位于项目根目录
OPENSIM_WORKER = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "opensim_worker.py")
)

# 临时文件目录
OPENSIM_TMP = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "exports", "opensim_tmp")
)


class OpenSimThread(BaseAnalysisThread):
    progress = Signal(int)
    log      = Signal(str)
    finished = Signal(dict)

    def __init__(self, angles, torques, fps, body_weight):
        super().__init__()
        self.angles      = angles
        self.torques     = torques
        self.fps         = fps
        self.body_weight = body_weight

    def run(self):
        os.makedirs(OPENSIM_TMP, exist_ok=True)
        in_f  = os.path.join(OPENSIM_TMP, "osim_input.json")
        out_f = os.path.join(OPENSIM_TMP, "osim_output.json")

        # 预检：Python 解释器
        if not os.path.isfile(OPENSIM_PYTHON):
            self.finished.emit({
                "error": "找不到 Python 解释器：\n" + OPENSIM_PYTHON
            })
            return

        # 预检：worker 脚本
        if not os.path.isfile(OPENSIM_WORKER):
            self.finished.emit({
                "error": "找不到 opensim_worker.py：\n" + OPENSIM_WORKER
            })
            return

        # 写入输入数据
        try:
            with open(in_f, "w", encoding="utf-8") as f:
                json.dump({
                    "angles":      self.angles,
                    "torques":     self.torques,
                    "fps":         self.fps,
                    "body_weight": self.body_weight,
                }, f, ensure_ascii=False)
        except Exception as e:
            self.finished.emit({"error": "写入输入文件失败：" + str(e)})
            return

        self.log.emit("🔬 启动肌力分析子进程...")
        self.log.emit("   Python : " + OPENSIM_PYTHON)
        self.log.emit("   Worker : " + OPENSIM_WORKER)
        self.progress.emit(3)

        try:
            proc = subprocess.Popen(
                [OPENSIM_PYTHON, OPENSIM_WORKER,
                 "--input", in_f, "--output", out_f],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )

            # 实时读取 stdout
            while True:
                if not self._running:
                    proc.terminate()
                    self.finished.emit({"error": "用户手动停止分析"})
                    return

                line = proc.stdout.readline()
                if not line and proc.poll() is not None:
                    break
                line = line.strip()
                if not line:
                    continue

                try:
                    msg = json.loads(line)
                    if "progress" in msg:
                        self.progress.emit(int(msg["progress"]))
                    if "error" in msg:
                        self.log.emit("⚠️ " + str(msg["error"]))
                    if msg.get("status") == "done":
                        self.log.emit("✅ 子进程报告完成")
                except (json.JSONDecodeError, ValueError):
                    if line:
                        self.log.emit("   " + line)

            stderr_out = proc.stderr.read().strip()
            if stderr_out:
                self.log.emit("⚠️ stderr：")
                for ln in stderr_out[:600].splitlines():
                    self.log.emit("   " + ln)

            if proc.returncode != 0:
                self.finished.emit({
                    "error": (
                        "子进程退出码 " + str(proc.returncode) + "\n" +
                        ("stderr: " + stderr_out[:200] if stderr_out else
                         "（stderr为空，通常是 import 错误）\n\n"
                         "请在命令行运行以下命令检查环境：\n"
                         "  python opensim_worker.py --input test.json --output out.json")
                    )
                })
                return

            if not os.path.exists(out_f):
                self.finished.emit({"error": "输出文件未生成"})
                return

            with open(out_f, "r", encoding="utf-8") as f:
                result = json.load(f)

            # 显示分析模式
            mode = result.get("mode", "unknown")
            if mode == "biomech_estimate":
                self.log.emit("📊 使用生物力学估算模式（Hill肌肉模型）")
            elif mode == "opensim":
                self.log.emit("🏆 使用 OpenSim 静态优化模式")

            for log_line in result.get("log", []):
                self.log.emit("   " + log_line)

            self.progress.emit(100)
            self.log.emit("✅ 肌力分析完成")
            self.finished.emit(result)

        except FileNotFoundError:
            self.finished.emit({
                "error": "找不到 Python 解释器：" + OPENSIM_PYTHON
            })
        except Exception as e:
            self.finished.emit({"error": str(e)})

