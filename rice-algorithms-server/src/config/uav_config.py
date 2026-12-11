"""UAV 多光谱模块资源与目录配置（对齐 rgb / satellite config 约定）。"""
from __future__ import annotations

import os
from pathlib import Path

_CONFIG_DIR = Path(__file__).resolve().parent
_SRC_DIR = _CONFIG_DIR.parent
RESOURCES_DIR = (_SRC_DIR / "resources" / "uav").resolve()
BASE_DIR = str(RESOURCES_DIR)

DEFAULT_INPUT_BASE = RESOURCES_DIR / "input"
DEFAULT_OUTPUT_BASE = RESOURCES_DIR / "outputs"
DEFAULT_TMP_ROOT = RESOURCES_DIR / "tmp"


def get_input_base() -> Path:
    """输入目录：INPUT_BASE，默认 resources/uav/input。"""
    return Path(os.getenv("INPUT_BASE", str(DEFAULT_INPUT_BASE))).expanduser().resolve()


def get_output_base() -> Path:
    """产物输出目录：OUTPUT_BASE，默认 resources/uav/outputs。"""
    return Path(os.getenv("OUTPUT_BASE", str(DEFAULT_OUTPUT_BASE))).expanduser().resolve()


def get_tmp_root() -> Path:
    """临时目录：TMP_ROOT，默认 resources/uav/tmp。"""
    return Path(os.getenv("TMP_ROOT", str(DEFAULT_TMP_ROOT))).expanduser().resolve()


INPUT_BASE = get_input_base()
OUTPUT_BASE = get_output_base()
TMP_ROOT = get_tmp_root()

# 对外静态访问前缀（OUTPUT_URL_PREFIX，默认 /_out/）
OUTPUT_URL_PREFIX = os.environ.get("OUTPUT_URL_PREFIX", "/_out/").rstrip("/") + "/"


def get_assets_dir() -> Path:
    return RESOURCES_DIR / "assets"


def get_index_html_path() -> Path:
    """P1：assets/pages/index.html（B 收尾后不再回退 legacy web/）。"""
    return get_assets_dir() / "pages" / "index.html"


INDEX_HTML_PATH = str(get_index_html_path())


# ---------------------------------------------------------------------------
# UAV 运行时环境参数（dataclass；默认与代码一致，可由 OS env / YAML overlay 覆盖）
# 对应 application_config ENV_BINDINGS 的 uav.*（不写在 application.yml 默认段）
# ---------------------------------------------------------------------------
from dataclasses import dataclass


def _env_truthy(name: str, *, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except Exception:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except Exception:
        return default


@dataclass(frozen=True)
class UavRuntimeSettings:
    """UAV 多光谱处方运行时开关（从环境变量加载）。"""

    # 单像素施肥量上限 kg/ha（MAX_FERT_LIMIT）
    max_fert_limit: float
    # 作物区 OSAVI 分割阈值（CROP_OSAVI_THRESH）
    crop_osavi_thresh: float
    # OSAVI 回退阈值（CROP_OSAVI_FALLBACK_THRESH）
    crop_osavi_fallback_thresh: float
    # 作物区最小有效像素数（CROP_MIN_PIXELS）
    crop_min_pixels: int
    # KMeans 最大拟合样本数（KMEANS_MAX_FIT_SAMPLES）
    kmeans_max_fit_samples: int
    # 是否定期清理 input 任务目录（CLEANUP_INPUT_TASKS；与 satellite 共用 env 名）
    cleanup_input_tasks: bool
    # input 保留天数（INPUT_RETENTION_DAYS）
    input_retention_days: int
    # 是否严格校验 TIFF 魔数（STRICT_TIFF_MAGIC）
    strict_tiff_magic: bool
    # RQ 队列名，独立于 satellite smart_crop（UAV_SMART_RICE_QUEUE，默认 uav_rx）
    smart_rice_queue: str


def load_uav_runtime_settings() -> UavRuntimeSettings:
    """从环境变量构建 UAV 运行时配置（缺省用产品默认值）。"""
    queue = (os.getenv("UAV_SMART_RICE_QUEUE", "") or "").strip() or "uav_rx"
    return UavRuntimeSettings(
        max_fert_limit=_env_float("MAX_FERT_LIMIT", 700.0),
        crop_osavi_thresh=_env_float("CROP_OSAVI_THRESH", 0.2),
        crop_osavi_fallback_thresh=_env_float("CROP_OSAVI_FALLBACK_THRESH", 0.1),
        crop_min_pixels=max(1, _env_int("CROP_MIN_PIXELS", 10)),
        kmeans_max_fit_samples=max(0, _env_int("KMEANS_MAX_FIT_SAMPLES", 200_000)),
        cleanup_input_tasks=_env_truthy("CLEANUP_INPUT_TASKS", default=True),
        input_retention_days=max(1, _env_int("INPUT_RETENTION_DAYS", 7)),
        strict_tiff_magic=_env_truthy("STRICT_TIFF_MAGIC", default=False),
        smart_rice_queue=queue,
    )


# RQ 队列名（L0.6）：独立于 satellite 的 smart_crop，避免混队
TASK_QUEUE_NAME = load_uav_runtime_settings().smart_rice_queue


class Config:
    def __init__(
        self,
        input_dir="resources/input/",
        output_root: str | None = None,
        Ns=100,
        DAT=30,
        shapefile_step=10,
        raster_width=1000,
        multi_band_filename="multi_band_image.tif",
        multi_band_path=None,
        band_order="R,G,B,RE,NIR",
        fertilizer_type="urea",
        nitrogen_percent=None,
        levels=3,
        level_rates=None,
        classification_mode="kmeans",
    ):
        self.field_boundary_path = os.path.join(input_dir, "faycn.shp")
        self.multi_band_path = multi_band_path if multi_band_path else os.path.join(input_dir, multi_band_filename)
        self.band_order_raw = band_order
        self.band_order = [b.strip().upper() for b in band_order.split(",")] if band_order.upper() != "AUTO" else None
        self.red_path = None
        self.green_path = None
        self.blue_path = None
        self.rededge_path = None
        self.nir_path = None

        self.output_root = OUTPUT_BASE if output_root is None else Path(output_root).resolve()
        self.output_dir = None

        self.Ns = Ns
        self.DAT = DAT
        self.shapefile_step = shapefile_step
        self.raster_width = raster_width

        self.fertilizer_type = fertilizer_type
        self.classification_mode = classification_mode
        self.levels = levels
        self.level_rates = level_rates

        default_percent_map = {
            "urea": 46.0,
            "ammonium_sulfate": 21.0,
            "mono_ammonium_phosphate": 11.0,
        }
        if fertilizer_type == "custom":
            if nitrogen_percent is None:
                raise ValueError("自定义肥料需提供 --nitrogen-percent")
            self.nitrogen_percent = float(nitrogen_percent)
        else:
            self.nitrogen_percent = default_percent_map.get(fertilizer_type, 46.0)
        self.nitrogen_fraction = self.nitrogen_percent / 100.0

        if self.level_rates is not None:
            try:
                self.level_rates = [float(x) for x in self.level_rates]
            except Exception:
                raise ValueError("level_rates 必须为数值列表")
