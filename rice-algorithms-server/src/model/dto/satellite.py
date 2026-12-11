"""卫星算法 API 入参 DTO（Pydantic）。"""
from __future__ import annotations

import json
from typing import Any, Dict

from pydantic import BaseModel, Field, field_validator, model_validator


class StartPrescriptionPathDTO(BaseModel):
    input_file_path: str | None = Field(None, description="多波段TIFF绝对路径")
    input_single_bands: Dict[str, str] | None = Field(
        None, description='单波段路径字典, 例如 {"R":"/path/R.tif", "G":"...", ...}'
    )
    output_folder: str | None = Field(None, description="【可选】指定输出目录。若不传，则默认走系统内部规则")
    crop_type: str = Field("rice", description="作物类型: rice | wheat")
    region_code: str | None = Field(None, description="区域校准: jiangsu | shanghai")


# 兼容旧名
StartPrescriptionPathReq = StartPrescriptionPathDTO


class MultispectralDiagnosisDTO(BaseModel):
    multi_band_path: str = Field(..., description="卫星影像路径")
    fertilizer_type: str = Field("urea", description="肥料类型")
    nitrogen_percent: float | None = Field(None, description="自定义肥料氮含量")
    Ns: float = Field(100.0, description="标准纯氮量")
    DAT: int = Field(30, description="生育天数（历史字段 DAT）")
    crop_type: str = Field("rice", description="作物类型: rice | wheat")
    R_product: float | None = Field(None, description="商品肥基准施用量(kg/亩)，为空时由 Ns 折算")
    band_order: str = Field("AUTO", description="波段顺序")


MultispectralDiagnosisReq = MultispectralDiagnosisDTO


def _coerce_optional_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _coerce_int(value: Any, *, field_name: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field_name} 非法")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not value.is_integer():
            raise ValueError(f"{field_name} 必须为整数")
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError(f"{field_name} 不能为空")
        try:
            num = float(text)
        except ValueError as exc:
            raise ValueError(f"{field_name} 非法") from exc
        if not num.is_integer():
            raise ValueError(f"{field_name} 必须为整数")
        return int(num)
    try:
        num = float(value)
    except Exception as exc:
        raise ValueError(f"{field_name} 非法") from exc
    if not float(num).is_integer():
        raise ValueError(f"{field_name} 必须为整数")
    return int(num)


def _coerce_aoi_geojson(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError("aoi_geojson 不能为空")
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError("aoi_geojson 不是合法 JSON") from exc
        if isinstance(parsed, dict):
            return parsed
        raise ValueError("aoi_geojson 必须是 GeoJSON 对象")
    raise ValueError("aoi_geojson 必须是对象或 JSON 字符串")


class GenRxFromAutoDTO(BaseModel):
    """自动 STAC 处方入参（兼容 AutoPrescriptionReq / GenRxFromAutoReq）。"""

    aoi_geojson: dict[str, Any] = Field(..., description="前端画出的感兴趣区域")
    date_start: str = Field(..., description="YYYY-MM-DD")
    date_end: str = Field(..., description="YYYY-MM-DD")
    max_cloud_cover: int = Field(15, description="最大云量")
    fertilizer_type: str = Field("urea", description="肥料类型")
    nitrogen_percent: float | None = Field(None, description="自定义肥料氮含量(%)")
    DAT: int = Field(30, description="生育天数（历史字段 DAT）")
    crop_type: str = Field("rice", description="作物类型: rice | wheat")
    Ns: float = Field(100.0, description="标准纯氮量(kg N/ha)")
    R_product: float = Field(15.0, description="商品肥基准施用量(kg/亩)")
    target_fertilization_date: str | None = Field(None, description="目标追肥日期 YYYY-MM-DD，缺省按 date_end")
    max_scene_age_days: int = Field(10, description="卫星拍摄距目标追肥日的最大允许天数")
    qualitative_cloud_threshold: float = Field(25.0, description="超过该云量自动转定性模式")
    preferred_scene_id: str | None = Field(None, description="可选：指定优先使用的候选景 ID")
    push_mode: str = Field("local_qr", description="下发模式: local_qr | dji_cloud")
    drone_sn: str = Field("", description="无人机编号（dji_cloud 模式必填）")
    region_code: str | None = Field(None, description="区域校准: jiangsu | shanghai")
    # Spring 透传业务任务 ID；算法侧忽略即可
    prescription_task_id: str | None = Field(None, description="业务侧处方任务 ID（可选）")

    @field_validator("aoi_geojson", mode="before")
    @classmethod
    def _parse_aoi(cls, value: Any) -> dict[str, Any]:
        return _coerce_aoi_geojson(value)

    @field_validator(
        "max_cloud_cover",
        "DAT",
        "max_scene_age_days",
        mode="before",
    )
    @classmethod
    def _parse_ints(cls, value: Any, info) -> int:
        return _coerce_int(value, field_name=str(info.field_name))

    @field_validator(
        "target_fertilization_date",
        "preferred_scene_id",
        "region_code",
        "prescription_task_id",
        mode="before",
    )
    @classmethod
    def _parse_optional_str(cls, value: Any) -> str | None:
        return _coerce_optional_str(value)

    @field_validator("date_start", "date_end", mode="before")
    @classmethod
    def _parse_required_date(cls, value: Any) -> str:
        text = _coerce_optional_str(value)
        if not text:
            raise ValueError("日期不能为空")
        # 兼容前端偶发 ISO 时间戳
        if "T" in text:
            text = text.split("T", 1)[0]
        return text

    @model_validator(mode="after")
    def _normalize_drone_sn(self) -> "GenRxFromAutoDTO":
        if self.drone_sn is None:
            self.drone_sn = ""
        return self


GenRxFromAutoReq = GenRxFromAutoDTO


class AutoPrescriptionDTO(GenRxFromAutoDTO):
    """兼容旧自动处方入参；默认云量阈值 20。"""

    max_cloud_cover: int = Field(20, description="最大允许云量(0-100)")


AutoPrescriptionReq = AutoPrescriptionDTO


class AoiExtractDTO(BaseModel):
    file_id: str = Field(..., description="上传阶段返回的 file_id")
    aoi_geojson: dict[str, Any] = Field(..., description="WGS84 AOI 多边形（GeoJSON Polygon/MultiPolygon）")
    scale_factor: int = Field(2, description="SR 放大倍数")
    export_format: str = Field("geojson", description="导出格式：'shp' 或 'geojson'")
    regularization_preset: str = Field("standard")
    opening_iterations: int = Field(3)
    min_area_ratio: float = Field(0.01)
    max_area_ratio: float = Field(0.10)
    compactness_min: float = Field(0.16)
    elongation_max: float = Field(8.0)
    rectangularity_min: float = Field(0.40)
    edge_texture_factor: float = Field(0.58)
    veg_mask_percentile: float | None = Field(None, description="植被先验分位阈值，建议 50~70")
    sam_veg_keep_ratio: float | None = Field(None, description="SAM与植被先验交集最小保留率，建议 0.4~0.7")


AOIExtractReq = AoiExtractDTO


class RunListQueryDTO(BaseModel):
    """历史任务分页查询（兼容 page / pageSize 别名由路由绑定）。"""

    page_no: int = Field(1, ge=1, description="页码，从 1 开始")
    page_size: int = Field(20, ge=1, le=100, description="每页条数")
    status: str | None = Field(None, description="任务状态过滤")
    session_id: str | None = Field(None, description="会话 ID 过滤")
    created_time_from: str | None = Field(None, description="创建时间下限（ISO-8601）")
    created_time_to: str | None = Field(None, description="创建时间上限（ISO-8601）")


class DistrictQueryDTO(BaseModel):
    keywords: str = Field("中国", description="查询的行政区划名称")
    subdistrict: int = Field(1, ge=0, le=3, description="向下返回的级数")


class RxRenderTileQueryDTO(BaseModel):
    render_rel: str | None = None
    render_url: str | None = None
