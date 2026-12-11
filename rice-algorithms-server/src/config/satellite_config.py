'''
    配置管理
'''

import os
from pathlib import Path
from config.agronomy_config import (
    AGRONOMY_CONFIG_VERSION,
    AGRONOMY_THRESHOLDS,
    CROP_STAGE_CONFIG_MAP,
    RICE_STAGE_CONFIG,
    WHEAT_STAGE_CONFIG,
    get_crop_stage_params,
    get_agronomy_config_snapshot,
    get_rice_stage_params,
    get_wheat_stage_params,
)

# 资源目录：src/resources/satellite/
_CONFIG_DIR = Path(__file__).resolve().parent
_SRC_DIR = _CONFIG_DIR.parent
BASE_DIR = _SRC_DIR / "resources" / "satellite"
RESOURCES_DIR = BASE_DIR

# 统一规定：默认输入、输出、临时目录
DEFAULT_INPUT_BASE = RESOURCES_DIR / "input"
DEFAULT_OUTPUT_BASE = RESOURCES_DIR / "outputs"
DEFAULT_TMP_ROOT = RESOURCES_DIR / "tmp"

# 允许用环境变量覆盖默认目录（上线可改为 /data/outputs 等绝对路径）。
# 不在 application.yml 默认段配置：空串不会注入，且三模块共用 INPUT_BASE 等变量名。
def get_input_base() -> Path:
    """输入目录：INPUT_BASE，默认 resources/satellite/input。"""
    return Path(os.getenv("INPUT_BASE", str(DEFAULT_INPUT_BASE))).expanduser().resolve()


def get_output_base() -> Path:
    """产物输出目录：OUTPUT_BASE，默认 resources/satellite/outputs。"""
    return Path(os.getenv("OUTPUT_BASE", str(DEFAULT_OUTPUT_BASE))).expanduser().resolve()


def get_tmp_root() -> Path:
    """临时/预览目录：TMP_ROOT，默认 resources/satellite/tmp。"""
    return Path(os.getenv("TMP_ROOT", str(DEFAULT_TMP_ROOT))).expanduser().resolve()


INPUT_BASE = get_input_base()
OUTPUT_BASE = get_output_base()
TMP_ROOT = get_tmp_root()

# 对外静态访问前缀（OUTPUT_URL_PREFIX，默认 /_out/）
def get_output_url_prefix() -> str:
    return os.getenv("OUTPUT_URL_PREFIX", "/_out/").rstrip("/") + "/"


OUTPUT_URL_PREFIX = get_output_url_prefix()


# ---------------------------------------------------------------------------
# Satellite 运行时环境参数（dataclass；默认与代码一致，可由 OS env / YAML overlay 覆盖）
# 对应 application_config ENV_BINDINGS 的 satellite.*（不写在 application.yml 默认段）
# ---------------------------------------------------------------------------
from dataclasses import dataclass


def _env_truthy(name: str, *, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    try:
        return int(float(os.getenv(name, str(default)) or str(default)))
    except Exception:
        return default


def _env_str(name: str, default: str) -> str:
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip()


def _amap_key() -> str:
    from config.application_config import get_application_config

    return (get_application_config().satellite.amap_web_service_key or "").strip()


@dataclass(frozen=True)
class SatelliteRuntimeSettings:
    """卫星遥感处方运行时开关（从环境变量加载）。"""

    web_api_title: str
    app_logger_namespace: str
    task_logger_namespace: str
    smart_crop_queue: str
    stac_api_url: str
    require_redis_queue: bool
    rq_default_timeout: int
    auto_stac_timeout_sec: int
    auto_rx_timeout_sec: int
    upload_rx_timeout_sec: int
    stac_preflight_timeout_sec: int
    stac_candidate_limit: int
    stac_early_stop_on_ready: bool
    stac_max_read_pixels: int
    stac_max_aoi_ha: int
    stac_cache_ttl_sec: int
    stac_cache_max_entries: int
    stac_disk_cache_enabled: bool
    aoi_preview_mode: str
    aoi_preview_max_side: int
    aoi_max_window_width: int
    aoi_max_window_height: int
    aoi_stage_retention_seconds: int
    frontend_raster_parse_max_mb: int
    strict_tiff_magic: bool
    cleanup_input_tasks: bool
    input_retention_days: int
    sam_checkpoint_path: str
    agronomy_config_version: str
    amap_web_service_key: str
    tencent_map_key: str
    tencent_map_web_service_key: str
    snowflake_worker_id: int
    snowflake_datacenter_id: int
    persist_required: bool


def load_satellite_runtime_settings() -> SatelliteRuntimeSettings:
    """从环境变量构建卫星运行时配置（缺省用产品默认值）。"""
    queue = (
        (os.getenv("SMART_CROP_QUEUE") or os.getenv("SMART_RICE_QUEUE") or "").strip()
        or "smart_crop"
    )
    aoi_mode = _env_str("AOI_PREVIEW_MODE", "hybrid").lower()
    if aoi_mode not in {"image", "tiles", "hybrid"}:
        aoi_mode = "hybrid"
    tencent = _env_str("TENCENT_MAP_KEY", "") or _env_str("TENCENT_MAP_WEB_SERVICE_KEY", "")
    return SatelliteRuntimeSettings(
        web_api_title=_env_str("WEB_API_TITLE", "Crop Fertilizer Service - SAT"),
        app_logger_namespace=_env_str("APP_LOGGER_NAMESPACE", "smart_crop_app"),
        task_logger_namespace=_env_str("TASK_LOGGER_NAMESPACE", "smart_crop_tasks"),
        smart_crop_queue=queue,
        stac_api_url=_env_str(
            "STAC_API_URL", "https://earth-search.aws.element84.com/v1"
        ),
        require_redis_queue=_env_truthy("REQUIRE_REDIS_QUEUE", default=False),
        rq_default_timeout=max(1, _env_int("RQ_DEFAULT_TIMEOUT", 3600)),
        auto_stac_timeout_sec=max(1, _env_int("AUTO_STAC_TIMEOUT_SEC", 180)),
        # 与 context / 历史 YAML 一致（勿用旧脚本默认 300）
        auto_rx_timeout_sec=max(1, _env_int("AUTO_RX_TIMEOUT_SEC", 900)),
        upload_rx_timeout_sec=max(1, _env_int("UPLOAD_RX_TIMEOUT_SEC", 900)),
        stac_preflight_timeout_sec=max(1, _env_int("STAC_PREFLIGHT_TIMEOUT_SEC", 90)),
        stac_candidate_limit=max(1, _env_int("STAC_CANDIDATE_LIMIT", 1)),
        stac_early_stop_on_ready=_env_truthy("STAC_EARLY_STOP_ON_READY", default=True),
        stac_max_read_pixels=max(1, _env_int("STAC_MAX_READ_PIXELS", 2_000_000)),
        stac_max_aoi_ha=max(1, _env_int("STAC_MAX_AOI_HA", 2000)),
        stac_cache_ttl_sec=max(60, _env_int("STAC_CACHE_TTL_SEC", 86400)),
        stac_cache_max_entries=max(1, _env_int("STAC_CACHE_MAX_ENTRIES", 32)),
        stac_disk_cache_enabled=_env_truthy("STAC_DISK_CACHE_ENABLED", default=True),
        aoi_preview_mode=aoi_mode,
        aoi_preview_max_side=max(256, min(2048, _env_int("AOI_PREVIEW_MAX_SIDE", 1024))),
        aoi_max_window_width=max(256, _env_int("AOI_MAX_WINDOW_WIDTH", 3000)),
        aoi_max_window_height=max(256, _env_int("AOI_MAX_WINDOW_HEIGHT", 3000)),
        aoi_stage_retention_seconds=max(3600, _env_int("AOI_STAGE_RETENTION_SECONDS", 86400)),
        frontend_raster_parse_max_mb=max(
            1, min(512, _env_int("FRONTEND_RASTER_PARSE_MAX_MB", 24))
        ),
        strict_tiff_magic=_env_truthy("STRICT_TIFF_MAGIC", default=False),
        cleanup_input_tasks=_env_truthy("CLEANUP_INPUT_TASKS", default=True),
        input_retention_days=max(1, _env_int("INPUT_RETENTION_DAYS", 7)),
        sam_checkpoint_path=_env_str("SAM_CHECKPOINT_PATH", ""),
        agronomy_config_version=_env_str("AGRONOMY_CONFIG_VERSION", "jiangzhehu-v1.0"),
        amap_web_service_key=_amap_key(),
        tencent_map_key=tencent,
        tencent_map_web_service_key=_env_str("TENCENT_MAP_WEB_SERVICE_KEY", ""),
        snowflake_worker_id=max(0, min(31, _env_int("SATELLITE_SNOWFLAKE_WORKER_ID", 1))),
        snowflake_datacenter_id=max(
            0, min(31, _env_int("SATELLITE_SNOWFLAKE_DATACENTER_ID", 1))
        ),
        persist_required=_env_truthy("SATELLITE_PERSIST_REQUIRED", default=True),
    )


_SAT_RUNTIME = load_satellite_runtime_settings()
APP_LOGGER_NAMESPACE = _SAT_RUNTIME.app_logger_namespace
TASK_LOGGER_NAMESPACE = _SAT_RUNTIME.task_logger_namespace
TASK_QUEUE_NAME = _SAT_RUNTIME.smart_crop_queue
WEB_API_TITLE = _SAT_RUNTIME.web_api_title


# ---------------------------------------------------------------------------
# 亩/公顷换算常量 — 禁止在其他文件内硬编码 666.67 / /15.0 / *15.0
# 1 公顷 = 15 亩；1 亩 = 10000/15 m²
# ---------------------------------------------------------------------------
MU_PER_HA: float = 15.0
M2_PER_MU: float = 10000.0 / 15.0          # ≈ 666.6̄ m²/亩
KG_HA_TO_KG_MU: float = 1.0 / MU_PER_HA   # kg/ha → kg/亩
KG_MU_TO_KG_HA: float = MU_PER_HA          # kg/亩 → kg/ha


class PrescriptionError(ValueError):
    """Tagged business error compatible with legacy '[CODE] message' parsing."""

    def __init__(self, code: str, user_msg: str, detail: str = ""):
        self.code = str(code or "PARAM_INVALID").strip().upper() or "PARAM_INVALID"
        self.user_msg = str(user_msg or "参数错误，请检查输入后重试。").strip()
        self.detail = str(detail or "").strip()
        super().__init__(self.to_tagged_message())

    def to_tagged_message(self) -> str:
        suffix = f" | detail={self.detail}" if self.detail else ""
        return f"[{self.code}] {self.user_msg}{suffix}"



class Config:
    def __init__(self, input_dir="resources/input/", output_root: str | None = None, Ns=100, DAT=30, shapefile_step=10, raster_width=1000,
                 multi_band_filename="multi_band_image.tif", multi_band_path=None, band_order="R,G,B,RE,NIR",
                 fertilizer_type="urea", nitrogen_percent=None, levels=3, level_rates=None, classification_mode="kmeans"):
        from model.enums.satellite import SatelliteClassificationMode, SatelliteFertilizerType

        # 输入主体：田块边界 + 多波段影像
        self.field_boundary_path = os.path.join(input_dir, "faycn.shp")
        self.multi_band_path = multi_band_path if multi_band_path else os.path.join(input_dir, multi_band_filename)
        self.band_order_raw = band_order  # 保留原始输入（可能是 AUTO）
        self.band_order = [b.strip().upper() for b in band_order.split(',')] if band_order.upper() != 'AUTO' else None
        # 历史单波段路径仅用于兼容老脚本，不参与主流程
        self.red_path = None
        self.green_path = None
        self.blue_path = None
        self.rededge_path = None
        self.nir_path = None

        # 输出根目录：只保留 output_root，不在 Config 内部创建/拼接具体任务目录
        self.output_root = get_output_base() if output_root is None else Path(output_root).resolve()
        # 具体任务输出目录由 make_output_dir 统一生成；这里仅占位
        self.output_dir = None

        # 施肥模型参数
        self.Ns = Ns                  # 标准施氮量 kg/ha
        self.DAT = DAT                # 生育天数（历史字段名 DAT 保持兼容）
        self.shapefile_step = shapefile_step
        self.raster_width = raster_width

        # --- 新增：肥料参数 ---
        ft = SatelliteFertilizerType.parse_or_default(fertilizer_type, SatelliteFertilizerType.UREA)
        self.fertilizer_type = ft.code
        cm = SatelliteClassificationMode.parse_or_default(
            classification_mode, SatelliteClassificationMode.KMEANS
        )
        self.classification_mode = cm.code
        self.levels = levels
        self.level_rates = level_rates  # list or None (kg肥料/ha)

        # 肥料含氮率推断（百分比 -> 小数）
        if ft is SatelliteFertilizerType.CUSTOM:
            if nitrogen_percent is None:
                raise ValueError("自定义肥料需提供 --nitrogen-percent")
            self.nitrogen_percent = float(nitrogen_percent)
        else:
            default_n = ft.nitrogen_percent_default()
            self.nitrogen_percent = float(nitrogen_percent) if nitrogen_percent is not None else float(default_n or 46.0)
        self.nitrogen_fraction = self.nitrogen_percent / 100.0  # 氮占比（0-1）

        # 若用户未提供每级施肥量，则晚些在主流程中按最大最小施肥量自动生成
        if self.level_rates is not None:
            # 转换为 numpy 友好格式
            try:
                self.level_rates = [float(x) for x in self.level_rates]
            except Exception:
                raise ValueError("level_rates 必须为数值列表")
