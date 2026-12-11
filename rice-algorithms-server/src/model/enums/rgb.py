"""
RGB 算法域特有枚举。

公共状态 / 肥料 / 错误码：见 model.enums.common；此处提供兼容别名。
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

# ── 兼容别名（既有代码可继续 from model.enums.rgb import RgbRunStatus）──
RgbRunStatus = RunStatus
RgbNormalizedStatus = NormalizedStatus
RgbStageStatus = StageStatus
RgbErrorCode = ErrorCode
AlgoErrorCode = ErrorCode  # 历史别名


class RgbStageName(CodeDescEnum):
    PREPROCESS = ("影像预处理", "影像预处理")
    GROWTH = ("长势反演", "长势反演")
    DECISION = ("智能决策", "智能决策")
    RENDER = ("成果渲染", "成果渲染")

    @classmethod
    def default_pipeline(cls) -> list[dict]:
        return [{"name": m.code, "status": StageStatus.WAIT.code} for m in cls]


class RgbRunType(CodeDescEnum):
    ASYNC_UPLOAD = ("rgb_async_upload", "单影像异步上传")
    MULTIFILE = ("rgb_multifile", "多波段上传")
    THEMATIC = ("rgb_thematic", "专题图")


class RgbCallerSystem(CodeDescEnum):
    UNIFIED = ("rgb_unified_server", "RGB 统一服务")


class XMode(CodeDescEnum):
    RB = ("rb", "R-B 指数")
    GR = ("gr", "G-R / GRVI 指数")

    @classmethod
    def from_code(cls, code: str | None):
        if code is None:
            return None
        key = str(code).strip().lower()
        aliases = {
            "rb": cls.RB,
            "r-b": cls.RB,
            "gr": cls.GR,
            "g-r": cls.GR,
            "grvi": cls.GR,
        }
        return aliases.get(key)


class VegIndexMode(CodeDescEnum):
    EXG = ("exg", "ExG")
    VARI = ("vari", "VARI")


class CropVariety(CodeDescEnum):
    GENERAL = ("general", "通用")
    INDICA = ("indica", "籼稻")
    JAPONICA = ("japonica", "粳稻")

    def nr_coefficients(self) -> tuple[float, float]:
        mapping = {
            CropVariety.GENERAL: (9.82, 82.39),
            CropVariety.INDICA: (10.5, 85.0),
            CropVariety.JAPONICA: (8.9, 75.0),
        }
        return mapping[self]


class BoundaryMode(CodeDescEnum):
    AUTO = ("auto", "自动边界")
    SHP = ("shp", "上传 Shapefile/ZIP")
    BBOX = ("bbox", "影像包围盒")


class RgbStorageRole(CodeDescEnum):
    """alg_rgb_run_output.storage_role（与 DDL CHECK 对齐）。"""

    PRESCRIPTION_MAP = ("prescription_map", "处方图")
    PRESCRIPTION_LEVEL = ("prescription_level", "处方等级栅格")
    NITROGEN_REQUIREMENT = ("nitrogen_requirement", "氮需求")
    THEMATIC_AGB = ("thematic_agb", "AGB 专题")
    THEMATIC_PNC = ("thematic_pnc", "PNC 专题")
    THEMATIC_NNI = ("thematic_nni", "NNI 专题")
    THEMATIC_CLUSTER = ("thematic_cluster", "聚类专题")
    PRESCRIPTION_PREVIEW = ("prescription_preview", "处方预览")
    THEMATIC_FIGURE = ("thematic_figure", "专题图")
    REPORT_PDF = ("report_pdf", "PDF 报告")
    ZIP_BUNDLE = ("zip_bundle", "ZIP 包")
    METADATA_JSON = ("metadata_json", "元数据 JSON")
    OTHER = ("other", "其它")
