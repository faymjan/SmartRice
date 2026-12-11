"""Raster helpers: AOI stage dirs and COG/tile preview (no api/dao deps)."""
from utils.raster.aoi_stage import (
    AOI_STAGE_BASE,
    aoi_max_preview_side,
    aoi_max_window_wh,
    aoi_preview_mode,
    aoi_retention_seconds,
    aoi_stage_dir,
    cleanup_aoi_stage_dirs,
    configure_aoi_stage,
    frontend_raster_parse_max_mb,
)
from utils.raster.cog import (
    bounds_to_wgs84,
    estimate_preview_zoom_range,
    make_preview_rgb_u8,
    render_cog_tile_png,
    save_as_cog,
)

__all__ = [
    'AOI_STAGE_BASE',
    'configure_aoi_stage',
    'aoi_retention_seconds',
    'aoi_max_preview_side',
    'aoi_max_window_wh',
    'aoi_preview_mode',
    'frontend_raster_parse_max_mb',
    'cleanup_aoi_stage_dirs',
    'aoi_stage_dir',
    'make_preview_rgb_u8',
    'save_as_cog',
    'render_cog_tile_png',
    'estimate_preview_zoom_range',
    'bounds_to_wgs84',
]
