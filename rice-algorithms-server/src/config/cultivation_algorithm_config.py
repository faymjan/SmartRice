"""Cultivation 模块资源与目录配置（对齐 rgb / uav RESOURCES_DIR 约定）。"""
from __future__ import annotations

import os
from pathlib import Path

_CONFIG_DIR = Path(__file__).resolve().parent
_SRC_DIR = _CONFIG_DIR.parent
RESOURCES_DIR = (_SRC_DIR / "resources" / "cultivation_algorithm").resolve()
SERVICE_DIR = (_SRC_DIR / "service" / "cultivation_algorithm").resolve()
BASE_DIR = RESOURCES_DIR

INPUT_DIR = RESOURCES_DIR / "input"
OUTPUT_DIR = RESOURCES_DIR / "output"
FONTS_DIR = RESOURCES_DIR / "fonts"
DATA_DIR = RESOURCES_DIR / "data"
WEB_DIR = RESOURCES_DIR / "web"

RESOURCE_DIRS = (INPUT_DIR, OUTPUT_DIR, FONTS_DIR, DATA_DIR)


def get_output_dir() -> Path:
    """可写产物目录；允许 ``CULTIVATION_OUTPUT_DIR`` 覆盖（运维/测试）。"""
    raw = os.getenv("CULTIVATION_OUTPUT_DIR", "").strip()
    if raw:
        return Path(raw).expanduser().resolve()
    return OUTPUT_DIR


def get_index_html_path() -> Path:
    """P1：assets/pages/index.html；legacy web/index.html 作回退。"""
    assets_page = RESOURCES_DIR / "assets" / "pages" / "index.html"
    if assets_page.is_file():
        return assets_page
    return WEB_DIR / "index.html"


INDEX_HTML_PATH = str(get_index_html_path())


def ensure_resource_dirs() -> None:
    for directory in RESOURCE_DIRS:
        directory.mkdir(parents=True, exist_ok=True)
