from __future__ import annotations

import pytest

from service.scientific_validity import (
    CURRENT_ALGORITHM_SOURCE_COMMITS,
    INVALIDATED,
    VALID,
    VALIDITY_REVIEW_REQUIRED,
    annotate_current_result,
    classify_historical_result,
)
from service.satellite_busi_finalize import build_result_snapshot as satellite_snapshot
from service.satellite_rx_service import (
    _satellite_result_provenance_gap,
    _satellite_source_provenance,
)
from service.uav_busi_finalize import build_result_snapshot as uav_snapshot


def test_current_result_is_valid_but_provenance_remains_partial():
    result = annotate_current_result({}, "rgb")
    validity = result["scientific_validity"]
    assert validity["status"] == VALID
    assert validity["algorithm_source_commit"] == CURRENT_ALGORITHM_SOURCE_COMMITS["rgb"]
    assert validity["p0_implementation_correctness"] == "PASS"
    assert validity["scientific_provenance"] == "PARTIAL"


def test_m3m_phase5_result_is_invalidated_without_deleting_artifact():
    validity = classify_historical_result(
        "uav_multispectral",
        {"artifact": "phase5/20260826/rice_prescription_ms.tif", "valid_pixels": 9054},
    )
    assert validity["status"] == INVALIDATED
    assert validity["reason"] == "M3M_P0_001_MASK_SCOPE"
    assert validity["recompute_required"] is True


def test_rgb_invalidation_is_conditional():
    affected = classify_historical_result(
        "rgb", {"nni_available": False, "fallback_mode": "continuous_fallback"}
    )
    normal = classify_historical_result("rgb", {"nni_for_nr": "used"})
    unknown = classify_historical_result("rgb", {"stats": {}})
    assert affected["status"] == INVALIDATED
    assert normal["status"] == VALID
    assert unknown["status"] == VALIDITY_REVIEW_REQUIRED


def test_satellite_invalidation_uses_asset_transform_not_blanket_policy():
    affected = classify_historical_result(
        "satellite",
        {"scene_metadata": {"stac_url": "https://stac/item", "radiometry": {
            "red": {"scale": 0.0001, "offset": -0.1},
            "nir": {"scale": 0.0001, "offset": -0.1},
        }}},
    )
    equivalent = classify_historical_result(
        "satellite",
        {"scene_metadata": {"stac_url": "https://stac/item", "radiometry": {
            "red": {"scale": 0.0001, "offset": 0.0},
            "nir": {"scale": 0.0001, "offset": 0.0},
        }}},
    )
    unknown = classify_historical_result(
        "satellite", {"scene_metadata": {"stac_url": "https://stac/item"}}
    )
    assert affected["status"] == INVALIDATED
    assert equivalent["status"] == VALID
    assert unknown["status"] == VALIDITY_REVIEW_REQUIRED


def test_uav_and_satellite_ledgers_retain_identity_and_validity():
    common = {
        "canonical_execution": {"source_commit": CURRENT_ALGORITHM_SOURCE_COMMITS["uav"]},
        "scientific_validity": {"status": VALID},
    }
    assert uav_snapshot(common)["canonical_execution"]["source_commit"] == CURRENT_ALGORITHM_SOURCE_COMMITS["uav"]
    assert satellite_snapshot(common)["scientific_validity"]["status"] == VALID


def test_satellite_source_provenance_is_explicit_about_missing_asset_metadata():
    result = {
        "scene_metadata": {"id": "S2_TEST", "stac_url": "https://stac/items/S2_TEST"},
        "canonical_execution": {"source_commit": CURRENT_ALGORITHM_SOURCE_COMMITS["satellite"]},
    }
    provenance = _satellite_source_provenance(result)
    gap = _satellite_result_provenance_gap(result)
    assert provenance["stac_item_id"] == "S2_TEST"
    assert provenance["algorithm_source_commit"] == CURRENT_ALGORITHM_SOURCE_COMMITS["satellite"]
    assert gap["status"] == "PRESENT"
    assert "radiometry" in gap["missing_fields"]


def test_current_validity_uses_service_specific_commit_and_unknown_fails_closed():
    assert annotate_current_result({}, "cultivation")["scientific_validity"]["algorithm_source_commit"] == CURRENT_ALGORITHM_SOURCE_COMMITS["cultivation"]
    with pytest.raises(ValueError, match="unsupported algorithm mode"):
        annotate_current_result({}, "phenology")
