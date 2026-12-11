"""
卫星算法域特有枚举。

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

# ── 兼容别名 ──
SatelliteRunStatus = RunStatus
SatelliteNormalizedStatus = NormalizedStatus
SatelliteStageStatus = StageStatus
SatelliteErrorCode = ErrorCode
SatelliteFertilizerType = FertilizerType
SatelliteClassificationMode = ClassificationMode
AlgoErrorCode = ErrorCode


class SatelliteStageName(CodeDescEnum):
    """默认上传处方四阶段。"""

    PREPROCESS = ("影像读取与预处理", "影像读取与预处理")
    GROWTH = ("长势反演与指数计算", "长势反演与指数计算")
    DECISION = ("智能决策与处方生成", "智能决策与处方生成")
    RENDER = ("专题图与报告渲染", "专题图与报告渲染")

    @classmethod
    def default_pipeline(cls) -> list[str]:
        return [m.code for m in cls]


class SatelliteAutoRxStageName(CodeDescEnum):
    """自动 STAC 检索处方四阶段。"""

    SEARCH = ("卫星影像检索", "卫星影像检索")
    PREPROCESS = ("影像读取与预处理", "影像读取与预处理")
    GROWTH = ("长势反演与指数计算", "长势反演与指数计算")
    DECISION = ("智能决策与处方生成", "智能决策与处方生成")

    @classmethod
    def default_pipeline(cls) -> list[str]:
        return [m.code for m in cls]


class SatellitePipeline(CodeDescEnum):
    DEFAULT = ("default", "上传/路径处方")
    AUTO_RX = ("auto_rx", "STAC 自动检索处方")


class SatelliteRunType(CodeDescEnum):
    ASYNC_UPLOAD = ("satellite_async_upload", "上传异步处方")
    ASYNC_PATH = ("satellite_async_path", "路径异步处方")
    AUTO_RX = ("satellite_auto_rx", "自动 STAC 处方")


class SatelliteCallerSystem(CodeDescEnum):
    UNIFIED = ("satellite_unified_server", "卫星统一服务")


class SatelliteOutputMode(CodeDescEnum):
    QUANTITATIVE = ("quantitative", "定量")
    QUALITATIVE = ("qualitative", "定性")


class SatelliteCropType(CodeDescEnum):
    RICE = ("rice", "水稻")
    WHEAT = ("wheat", "小麦")


class SatellitePushMode(CodeDescEnum):
    LOCAL_QR = ("local_qr", "本地二维码下发")
    DJI_CLOUD = ("dji_cloud", "大疆云下发")


class SatelliteRegionCode(CodeDescEnum):
    JIANGSU = ("jiangsu", "江苏")
    SHANGHAI = ("shanghai", "上海")


class SatelliteAoiExportFormat(CodeDescEnum):
    SHP = ("shp", "Shapefile")
    GEOJSON = ("geojson", "GeoJSON")


class SatelliteAoiRegularizationPreset(CodeDescEnum):
    CONSERVATIVE = ("conservative", "保守")
    STANDARD = ("standard", "标准")
    AGGRESSIVE = ("aggressive", "激进")


class SatelliteDownloadPackGroup(CodeDescEnum):
    PRESCRIPTION = ("prescription_bundle", "处方组")
    META = ("meta_bundle", "元数据组")
    MACHINE = ("prescription_machine", "农机组")
    OVERLAY = ("prescription_with_overlay", "处方叠加组")
    PROJECT_ALL = ("project_all", "完整产物")
    RASTERS_ALL = ("rasters_all", "高清栅格")
