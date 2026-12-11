"""RGB 模块资源与目录配置（对齐 satellite config 约定）。"""
from __future__ import annotations

import os
from pathlib import Path

_CONFIG_DIR = Path(__file__).resolve().parent
_SRC_DIR = _CONFIG_DIR.parent
RESOURCES_DIR = (_SRC_DIR / "resources" / "rgb_fertilizer").resolve()
BASE_DIR = str(RESOURCES_DIR)

DEFAULT_INPUT_BASE = RESOURCES_DIR / "input"
DEFAULT_OUTPUT_BASE = RESOURCES_DIR / "output"
DEFAULT_PREVIEW_BASE = RESOURCES_DIR / "preview"
DEFAULT_TMP_ROOT = RESOURCES_DIR / "tmp"


def get_input_base() -> Path:
    """输入目录：INPUT_BASE，默认 resources/rgb_fertilizer/input。"""
    return Path(os.getenv("INPUT_BASE", str(DEFAULT_INPUT_BASE))).expanduser().resolve()


def get_output_base() -> Path:
    """产物输出目录：OUTPUT_BASE，默认 resources/rgb_fertilizer/output。"""
    return Path(os.getenv("OUTPUT_BASE", str(DEFAULT_OUTPUT_BASE))).expanduser().resolve()


def get_preview_base() -> Path:
    """预览目录：PREVIEW_ROOT，默认 resources/rgb_fertilizer/preview。"""
    return Path(os.getenv("PREVIEW_ROOT", str(DEFAULT_PREVIEW_BASE))).expanduser().resolve()


def get_tmp_root() -> Path:
    """临时目录：TMP_ROOT，默认 resources/rgb_fertilizer/tmp。"""
    return Path(os.getenv("TMP_ROOT", str(DEFAULT_TMP_ROOT))).expanduser().resolve()


INPUT_ROOT = str(get_input_base())
DEFAULT_OUTPUT_ROOT = str(get_output_base())
PREVIEW_ROOT = str(get_preview_base())
TMP_ROOT = str(get_tmp_root())


def get_assets_dir() -> Path:
    return RESOURCES_DIR / "assets"


def get_index_html_path() -> Path:
    """P1：assets/pages/index.html；legacy web/index.html 作回退。"""
    assets_page = get_assets_dir() / "pages" / "index.html"
    if assets_page.is_file():
        return assets_page
    legacy = RESOURCES_DIR / "web" / "index.html"
    return legacy


INDEX_HTML_PATH = str(get_index_html_path())


# ---------------------------------------------------------------------------
# RGB 运行时环境参数（dataclass；默认与代码一致，可由 OS env / YAML overlay 覆盖）
# 对应 application_config ENV_BINDINGS 的 rgb.* → SMART_*（不写在 application.yml 默认段）
# ---------------------------------------------------------------------------
from dataclasses import dataclass


def _env_truthy(name: str, *, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None or str(raw).strip() == "":
        return default
    return str(raw).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class RgbRuntimeSettings:
    """RGB 处方算法运行时开关（从环境变量加载）。"""

    # 植被指数通道模式：rb / pnc 等（SMART_X_MODE）
    x_mode: str
    # PNC 模式缩放系数（SMART_PNC_SCALE）
    pnc_scale: float
    # 植被指数类型：exg 等（SMART_VEG_INDEX_MODE）
    veg_index_mode: str
    # 计算像素上限，超出则降采样（SMART_MAX_PIXELS_FOR_COMPUTE）
    max_pixels_for_compute: int
    # 是否严格信任输入 CRS；False 时对可疑 EPSG:4326 做额外检查（SMART_TRUST_CRS_STRICT）
    trust_crs_strict: bool
    # 测试模式：跳过重型产物（专题图/PDF/ZIP 等）（SMART_TEST_MODE）
    test_mode: bool

    @property
    def skip_heavy_artifacts(self) -> bool:
        """测试模式或 pytest 下跳过重型产物。"""
        return self.test_mode or bool(os.environ.get("PYTEST_CURRENT_TEST"))


def load_rgb_runtime_settings() -> RgbRuntimeSettings:
    """从环境变量构建 RGB 运行时配置（缺省用产品默认值）。"""
    try:
        pnc_scale = float(os.getenv("SMART_PNC_SCALE", "10.0"))
    except Exception:
        pnc_scale = 10.0
    try:
        max_pixels = int(os.getenv("SMART_MAX_PIXELS_FOR_COMPUTE", "1000000"))
    except Exception:
        max_pixels = 1_000_000
    return RgbRuntimeSettings(
        x_mode=(os.getenv("SMART_X_MODE", "rb") or "rb").strip().lower(),
        pnc_scale=pnc_scale,
        veg_index_mode=(os.getenv("SMART_VEG_INDEX_MODE", "exg") or "exg").strip().lower(),
        max_pixels_for_compute=max(1, max_pixels),
        # 默认严格；仅显式 SMART_TRUST_CRS_STRICT=0 时关闭
        trust_crs_strict=str(os.getenv("SMART_TRUST_CRS_STRICT", "1")).strip() != "0",
        test_mode=_env_truthy("SMART_TEST_MODE", default=False),
    )


# ---------------------------------------------------------------------------
# 处方算法 Config（单次任务业务参数，与路径 / 运行时环境配置分离）
# ---------------------------------------------------------------------------
from datetime import datetime


class Config:
    def __init__(
        self,
        input_dir="resources/input/",
        output_root="resources/output/",
        Ns=100,
        DAT=30,
        shapefile_step=10,
        raster_width=1000,
        multi_band_filename="multi_band_image.tif",
        multi_band_path=None,
        fertilizer_type="urea",
        nitrogen_percent=None,
        levels=3,
        level_rates=None,
        classification_mode="kmeans",
        x_mode: str = "rb",
        pnc_scale: float = 1000.0,
        boundary_mode: str = "auto",
        field_boundary_path: str | None = None,
        crop_variety: str = "general",
    ):
        self.boundary_mode = str(boundary_mode or "auto").lower()
        self.field_boundary_path = field_boundary_path if field_boundary_path else None
        self.multi_band_path = multi_band_path if multi_band_path else os.path.join(input_dir, multi_band_filename)

        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        self.output_root = output_root
        # Smart Rice 兼容层约定：output_root 即本地产物目录
        self.output_dir = output_root
        self.run_stamp = timestamp

        self.Ns = Ns
        self.DAT = DAT
        self.shapefile_step = shapefile_step
        self.raster_width = raster_width

        self.fertilizer_type = fertilizer_type
        self.classification_mode = classification_mode
        self.levels = levels
        self.level_rates = level_rates

        self.x_mode = x_mode
        self.pnc_scale = float(pnc_scale) if pnc_scale is not None else 1000.0
        self.crop_variety = str(crop_variety or "general").strip().lower()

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
