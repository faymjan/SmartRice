import threading
import time
import uuid
from datetime import datetime

from model.enums.rgb import RgbRunStatus, RgbStageName, RgbStageStatus


class ProgressManager:
    """简单的内存任务进度管理器 (线程安全).

    注意：RGB 业务主路径（service.rgb_algorithm_service）已改用
    TaskProgressStore + AppCache（spring.cache.type）。本类仅保留给算法包内部/单测。
    """

    def __init__(self, *, ttl_seconds: int = 3600, max_tasks: int = 256, max_logs_per_task: int = 200):
        self._lock = threading.RLock()
        self._tasks = {}
        self._ttl_seconds = max(60, int(ttl_seconds))
        self._max_tasks = max(16, int(max_tasks))
        self._max_logs_per_task = max(20, int(max_logs_per_task))

    def _now_str(self):
        return datetime.now().strftime("%H:%M:%S")

    def _trim_logs(self, task: dict):
        logs = task.get("logs") or []
        if len(logs) > self._max_logs_per_task:
            task["logs"] = logs[-self._max_logs_per_task :]

    def _build_default_stages(self) -> list[dict]:
        return RgbStageName.default_pipeline()

    def _apply_stage_locked(self, task: dict, stage: int | None):
        if stage is None:
            return
        stages = task.get("stages")
        if not isinstance(stages, list) or len(stages) != 4:
            stages = self._build_default_stages()
            task["stages"] = stages
        try:
            sidx = max(0, min(3, int(stage)))
        except Exception:
            return
        for idx in range(4):
            if idx < sidx:
                stages[idx]["status"] = RgbStageStatus.FINISH.code
            elif idx == sidx:
                stages[idx]["status"] = RgbStageStatus.PROCESS.code
            elif stages[idx].get("status") not in {RgbStageStatus.ERROR.code}:
                stages[idx]["status"] = RgbStageStatus.WAIT.code
        task["current_stage"] = sidx

    def _cleanup_locked(self, now: float | None = None):
        now = time.time() if now is None else float(now)
        terminal = RgbRunStatus.terminal_codes()
        to_del = []
        for tid, v in self._tasks.items():
            finished_at = v.get("finished_at") or v.get("start_time") or now
            if v.get("status") in terminal and (now - float(finished_at)) > self._ttl_seconds:
                to_del.append(tid)
            elif (now - float(v.get("start_time") or now)) > max(
                self._ttl_seconds * 6, self._ttl_seconds + 3600
            ):
                to_del.append(tid)
        for tid in to_del:
            self._tasks.pop(tid, None)
        if len(self._tasks) > self._max_tasks:
            ranked = sorted(
                self._tasks.items(),
                key=lambda item: (
                    item[1].get("status") == RgbRunStatus.RUNNING.code,
                    item[1].get("finished_at") or item[1].get("start_time") or 0.0,
                ),
            )
            overflow = len(self._tasks) - self._max_tasks
            for tid, _task in ranked[:overflow]:
                self._tasks.pop(tid, None)

    def create_task(self):
        tid = uuid.uuid4().hex
        with self._lock:
            self._cleanup_locked()
            self._tasks[tid] = {
                "progress": 0,
                "status": RgbRunStatus.RUNNING.code,
                "message": "任务已创建",
                "logs": [{"time": self._now_str(), "msg": "任务已创建，准备解析影像数据..."}],
                "stages": self._build_default_stages(),
                "current_stage": 0,
                "result": None,
                "error": None,
                "start_time": time.time(),
                "finished_at": None,
            }
        return tid

    def update(self, tid, progress=None, message=None, stage=None):
        with self._lock:
            if tid not in self._tasks:
                return
            if progress is not None:
                self._tasks[tid]["progress"] = max(0, min(100, int(progress)))
            if message:
                self._tasks[tid]["message"] = message
                if not self._tasks[tid]["logs"] or self._tasks[tid]["logs"][-1]["msg"] != message:
                    self._tasks[tid]["logs"].append({"time": self._now_str(), "msg": message})
                    self._trim_logs(self._tasks[tid])
            self._apply_stage_locked(self._tasks[tid], stage)

    def finish(self, tid, result):
        with self._lock:
            if tid in self._tasks:
                self._tasks[tid]["progress"] = 100
                self._tasks[tid]["status"] = RgbRunStatus.SUCCEEDED.code
                self._tasks[tid]["message"] = "生成完成"
                self._tasks[tid]["result"] = result
                self._tasks[tid]["finished_at"] = time.time()
                stages = self._tasks[tid].get("stages")
                if isinstance(stages, list):
                    for s in stages:
                        if isinstance(s, dict):
                            s["status"] = RgbStageStatus.FINISH.code
                self._tasks[tid]["logs"].append(
                    {"time": self._now_str(), "msg": "✅ 诊断任务圆满完成，正在渲染结果..."}
                )
                self._trim_logs(self._tasks[tid])
                self._cleanup_locked()

    def fail(self, tid, error_msg):
        with self._lock:
            if tid in self._tasks:
                self._tasks[tid]["status"] = RgbRunStatus.FAILED.code
                self._tasks[tid]["message"] = error_msg
                self._tasks[tid]["error"] = error_msg
                self._tasks[tid]["finished_at"] = time.time()
                stages = self._tasks[tid].get("stages")
                cur = self._tasks[tid].get("current_stage")
                if isinstance(stages, list) and isinstance(cur, int) and 0 <= cur < len(stages):
                    stages[cur]["status"] = RgbStageStatus.ERROR.code
                self._tasks[tid]["logs"].append(
                    {"time": self._now_str(), "msg": f"❌ 任务异常终止: {error_msg}"}
                )
                self._trim_logs(self._tasks[tid])
                self._cleanup_locked()

    def get(self, tid):
        with self._lock:
            return self._tasks.get(tid)

    def attach_result_meta(self, tid: str, meta: dict):
        if not isinstance(meta, dict):
            return
        with self._lock:
            if tid not in self._tasks:
                return
            cur = self._tasks[tid].get("result")
            if not isinstance(cur, dict):
                cur = {}
            cur.update(meta)
            self._tasks[tid]["result"] = cur

    def cleanup(self, max_age_seconds=None):
        with self._lock:
            if max_age_seconds is not None:
                self._ttl_seconds = max(60, int(max_age_seconds))
            self._cleanup_locked()


progress_manager = ProgressManager()
