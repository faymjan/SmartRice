"""
UAV 算法域特有枚举。

公共状态 / 肥料：见 model.enums.common；此处提供兼容别名与 UAV 阶段名。
"""
from __future__ import annotations

from model.enums.base import CodeDescEnum
from model.enums.common import (
    ClassificationMode,
    FertilizerType,
    NormalizedStatus,
    RunStatus,
    StageStatus,
)
from model.enums.error_code import ErrorCode

UavRunStatus = RunStatus
UavNormalizedStatus = NormalizedStatus
UavStageStatus = StageStatus
UavErrorCode = ErrorCode
UavFertilizerType = FertilizerType
UavClassificationMode = ClassificationMode


class UavStageName(CodeDescEnum):
    PREPROCESS = ("影像读取与预处理", "影像读取与预处理")
    GROWTH = ("长势反演与指数计算", "长势反演与指数计算")
    DECISION = ("智能决策与处方生成", "智能决策与处方生成")
    RENDER = ("专题图与报告渲染", "专题图与报告渲染")

    @classmethod
    def default_pipeline(cls) -> list[dict]:
        return [{"name": m.code, "status": StageStatus.WAIT.code} for m in cls]


class UavRunType(CodeDescEnum):
    ASYNC_UPLOAD = ("uav_async_upload", "多光谱异步上传")
    MULTIFILE = ("uav_multifile", "多文件上传")
    PATH = ("uav_path", "路径模式")


class UavCallerSystem(CodeDescEnum):
    UNIFIED = ("uav_unified_server", "统一算法服务")
    STANDALONE = ("uav_standalone", "独立 UAV 进程")
