"""
跨算法域公共枚举：运行状态、阶段子状态、肥料/分级、通用错误码。

域特有枚举仍放在 model.enums.rgb / satellite。
"""
from __future__ import annotations

from model.enums.base import CodeDescEnum


class RunStatus(CodeDescEnum):
    """分析运行生命周期（PG 账本 + Redis 进度共用）。"""

    CREATED = ("created", "已创建")
    RUNNING = ("running", "运行中")
    SUCCEEDED = ("succeeded", "成功")
    FAILED = ("failed", "失败")
    CANCELLED = ("cancelled", "已取消")

    @classmethod
    def terminal_codes(cls) -> set[str]:
        return {cls.SUCCEEDED.code, cls.FAILED.code, cls.CANCELLED.code}

    def to_normalized(self) -> "NormalizedStatus":
        if self is RunStatus.SUCCEEDED:
            return NormalizedStatus.FINISHED
        if self is RunStatus.FAILED:
            return NormalizedStatus.ERROR
        if self is RunStatus.CANCELLED:
            return NormalizedStatus.ERROR
        if self is RunStatus.CREATED:
            return NormalizedStatus.QUEUED
        return NormalizedStatus.RUNNING

    @classmethod
    def from_legacy(cls, raw: str | None) -> "RunStatus":
        """兼容历史进度词：success/error/finished 等。"""
        key = str(raw or "").strip().lower()
        legacy = {
            "success": cls.SUCCEEDED,
            "done": cls.SUCCEEDED,
            "finished": cls.SUCCEEDED,
            "completed": cls.SUCCEEDED,
            "error": cls.FAILED,
            "fail": cls.FAILED,
            "failed": cls.FAILED,
            "pending": cls.CREATED,
            "waiting": cls.CREATED,
            "queued": cls.CREATED,
        }
        if key in legacy:
            return legacy[key]
        found = cls.from_code(key)
        return found if found is not None else cls.RUNNING


class NormalizedStatus(CodeDescEnum):
    """对外 progress 接口 normalized_status。"""

    FINISHED = ("finished", "已完成")
    ERROR = ("error", "失败")
    QUEUED = ("queued", "排队中")
    RUNNING = ("running", "运行中")


class StageStatus(CodeDescEnum):
    """流水线阶段子状态。"""

    WAIT = ("wait", "等待")
    PROCESS = ("process", "进行中")
    FINISH = ("finish", "完成")
    ERROR = ("error", "失败")


class FertilizerType(CodeDescEnum):
    UREA = ("urea", "尿素")
    AMMONIUM_SULFATE = ("ammonium_sulfate", "硫酸铵")
    MONO_AMMONIUM_PHOSPHATE = ("mono_ammonium_phosphate", "磷酸一铵")
    CUSTOM = ("custom", "自定义")

    def nitrogen_percent_default(self) -> float | None:
        mapping = {
            FertilizerType.UREA: 46.0,
            FertilizerType.AMMONIUM_SULFATE: 21.0,
            FertilizerType.MONO_AMMONIUM_PHOSPHATE: 11.0,
            FertilizerType.CUSTOM: None,
        }
        return mapping[self]

    def fertilizer_coefficient(self) -> float:
        """RGB 施肥系数；其它域可忽略。"""
        mapping = {FertilizerType.UREA: 0.8}
        return mapping.get(self, 0.6)


class ClassificationMode(CodeDescEnum):
    KMEANS = ("kmeans", "K-Means 分级")
