"""前端源码契约：卫星详情不得回退 render-tiles（与 RGB 一致）。"""
from __future__ import annotations

from pathlib import Path

WEB_HOOK = (
    Path(__file__).resolve().parents[3]
    / "web"
    / "src"
    / "views"
    / "Screen"
    / "prescription-gen"
    / "hooks"
    / "usePrescriptionMapLayerHook.ts"
)


def test_satellite_skips_render_tiles_fallback_like_rgb():
    assert WEB_HOOK.is_file(), f"missing {WEB_HOOK}"
    src = WEB_HOOK.read_text(encoding="utf-8")
    assert "algorithmMode === 'rgb' || algorithmMode === 'satellite'" in src
    idx = src.find("algorithmMode === 'rgb' || algorithmMode === 'satellite'")
    assert idx > 0
    window = src[idx : idx + 450]
    assert "跳过 render-tiles" in window


if __name__ == "__main__":
    test_satellite_skips_render_tiles_fallback_like_rgb()
    print("ALL PASS")
