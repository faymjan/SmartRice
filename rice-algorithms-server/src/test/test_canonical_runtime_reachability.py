from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _source(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_four_runtime_entrypoints_have_no_legacy_scientific_fallback():
    forbidden = {
        "service/rgb_algorithm_service.py": (
            "run_rgb_prescription(",
            "DEPRECATED legacy RGB runtime",
        ),
        "service/uav_busi_worker.py": (
            "generate_prescription(",
            "DEPRECATED legacy UAV runtime",
        ),
        "service/uav_algorithm_service.py": ("res = generate_prescription(",),
        "service/satellite_rx_service.py": (
            "generate_prescription_service(",
            "fetch_and_clip_sentinel2_stac(",
            "deprecated legacy scientific runtime",
        ),
    }
    for relative, tokens in forbidden.items():
        source = _source(relative)
        assert all(token not in source for token in tokens), relative


def test_runtime_selector_is_owned_only_by_fail_closed_client():
    offenders: list[str] = []
    for path in (ROOT / "service").glob("*.py"):
        if path.name == "canonical_algorithm_client.py":
            continue
        if "SMART_RICE_ALGORITHM_RUNTIME" in path.read_text(encoding="utf-8"):
            offenders.append(path.name)
    assert offenders == []


def test_canonical_calls_are_explicit_in_all_four_entrypoints():
    expected = {
        "service/cultivation_algorithm_service.py": "cultivation_submit",
        "service/rgb_algorithm_service.py": "run_canonical_rgb",
        "service/uav_busi_worker.py": "run_canonical_uav",
        "service/satellite_rx_service.py": "run_canonical_satellite_local",
    }
    for relative, token in expected.items():
        assert token in _source(relative), relative
