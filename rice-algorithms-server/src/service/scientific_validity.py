"""Scientific-validity metadata for canonical spatial prescription results.

This module contains lifecycle/provenance rules only.  It does not implement
or alter any agronomic calculation.  Historical classification is deliberately
conservative: unknown evidence is sent to review instead of being guessed.
"""
from __future__ import annotations

import math
from typing import Any, Iterable

from service.runtime_pins import source_commit

CURRENT_ALGORITHM_SOURCE_COMMITS = {
    "cultivation": source_commit("cultivation"),
    "rgb": source_commit("rgb"),
    "uav": source_commit("m3m"),
    "satellite": source_commit("satellite"),
}
P0_FIXED_COMMITS = {
    *CURRENT_ALGORITHM_SOURCE_COMMITS.values(),
    "ca67b79318c93200ba7d28b1b29345f908f01f21",
}
KNOWN_P0_VULNERABLE_COMMITS = {
    "6bb3542edbf81dc3fea60dbc980797d9157b1888",
    "de6fb5b",  # accepted as an abbreviated marker in exported fixture metadata
    "71dd660",
    "ddbf759",
    "fbe5da0f744d1ceebbbfc95a8d25e6b9911c0372",
}

VALID = "VALID"
INVALIDATED = "INVALIDATED"
VALIDITY_REVIEW_REQUIRED = "VALIDITY_REVIEW_REQUIRED"


def _normalized_mode(algorithm_mode: str) -> str:
    mode = str(algorithm_mode or "").strip().lower()
    if mode in {"m3m", "uav_multispectral", "multispectral"}:
        return "uav"
    if mode == "rgb_uav":
        return "rgb"
    if mode in {"sentinel2", "sentinel-2"}:
        return "satellite"
    return mode


def expected_source_commit(algorithm_mode: str) -> str:
    mode = _normalized_mode(algorithm_mode)
    try:
        return CURRENT_ALGORITHM_SOURCE_COMMITS[mode]
    except KeyError as exc:
        raise ValueError(f"unsupported algorithm mode: {mode or 'missing'}") from exc


def current_scientific_validity(algorithm_mode: str) -> dict[str, Any]:
    """Return a fresh metadata object for a result from the pinned build."""
    return {
        "status": VALID,
        "algorithm_source_commit": expected_source_commit(algorithm_mode),
        "p0_implementation_correctness": "PASS",
        "scientific_provenance": "PARTIAL",
        "recompute_required": False,
    }


def annotate_current_result(result: dict[str, Any], algorithm_mode: str) -> dict[str, Any]:
    """Attach additive validity metadata without changing result semantics."""
    result["scientific_validity"] = current_scientific_validity(algorithm_mode)
    return result


def classify_historical_result(
    algorithm_mode: str,
    *evidence_documents: dict[str, Any] | None,
) -> dict[str, Any]:
    """Classify exported historical metadata for P0 reuse safety.

    The returned object is suitable for a registry/result JSON annotation.
    Artifacts remain intact; invalidation only blocks current-result reuse.
    """
    documents = [doc for doc in evidence_documents if isinstance(doc, dict)]
    commit = _first_text(documents, {"algorithm_source_commit", "source_commit"})
    expected_commit = expected_source_commit(algorithm_mode)
    base = {
        "algorithm_source_commit": commit or None,
        "superseded_by_algorithm_commit": expected_commit,
        "p0_implementation_correctness": "PASS" if _is_fixed_commit(commit) else "HISTORICAL_OR_UNKNOWN",
        "scientific_provenance": "PARTIAL",
    }
    if _is_fixed_commit(commit):
        return {**base, "status": VALID, "recompute_required": False, "reason": "P0_FIXED_BUILD"}

    mode = _normalized_mode(algorithm_mode)
    if mode in {"uav", "m3m", "uav_multispectral", "multispectral"}:
        return _classify_m3m(documents, commit, base)
    if mode in {"rgb", "rgb_uav"}:
        return _classify_rgb(documents, base)
    if mode in {"satellite", "sentinel2", "sentinel-2"}:
        return _classify_satellite(documents, base)
    return _review(base, "ALGORITHM_MODE_UNRECOGNIZED")


def _classify_m3m(documents: list[dict[str, Any]], commit: str, base: dict[str, Any]) -> dict[str, Any]:
    texts = [text.lower() for text in _all_text(documents)]
    phase5_marker = any("phase5" in text or "phase 5" in text for text in texts)
    pixel_marker = any("9054" in text for text in texts)
    if _is_known_vulnerable(commit) or phase5_marker or pixel_marker:
        return {
            **base,
            "status": INVALIDATED,
            "recompute_required": True,
            "reason": "M3M_P0_001_MASK_SCOPE",
        }
    return _review(base, "M3M_SOURCE_VERSION_NOT_PROVABLE")


def _classify_rgb(documents: list[dict[str, Any]], base: dict[str, Any]) -> dict[str, Any]:
    available = _first_value(documents, {"nni_available", "has_nni"})
    nni_for_nr = _first_text(documents, {"nni_for_nr", "nni_source"}).lower()
    fallback = _first_text(
        documents,
        {"fallback", "fallback_mode", "nni_fallback", "continuous_fallback"},
    ).lower()
    synthetic = _first_value(documents, {"synthetic_gradient", "synthetic_gradient_used"})

    unavailable = available is False or nni_for_nr in {"unavailable", "missing", "not_used", "fallback"}
    continuous = fallback in {"continuous", "continuous_fallback", "gradient", "synthetic_gradient"}
    if synthetic is True:
        continuous = True
    if unavailable and continuous:
        return {
            **base,
            "status": INVALIDATED,
            "recompute_required": True,
            "reason": "RGB_P0_001_NNI_UNAVAILABLE_CONTINUOUS_FALLBACK",
        }
    if available is True or nni_for_nr in {"used", "available", "nni"}:
        return {**base, "status": VALID, "recompute_required": False, "reason": "RGB_NORMAL_NNI_PATH"}
    return _review(base, "RGB_NNI_FALLBACK_PATH_NOT_PROVABLE")


def _classify_satellite(documents: list[dict[str, Any]], base: dict[str, Any]) -> dict[str, Any]:
    transforms = _radiometry_transforms(documents)
    is_stac = bool(_first_text(documents, {"stac_url", "stac_item_id", "collection", "collection_id"}))
    data_source = _first_text(documents, {"data_source", "source_type", "input_mode"}).lower()

    if transforms:
        if all(_equivalent_to_legacy_scale(t) for t in transforms):
            return {
                **base,
                "status": VALID,
                "recompute_required": False,
                "reason": "SATELLITE_STAC_RADIOMETRY_EQUIVALENT_TO_LEGACY_FALLBACK",
            }
        return {
            **base,
            "status": INVALIDATED,
            "recompute_required": True,
            "reason": "SAT_P0_001_STAC_SCALE_OFFSET",
        }
    if data_source in {"local", "upload", "local_upload"} and not is_stac:
        return {
            **base,
            "status": VALID,
            "recompute_required": False,
            "reason": "SATELLITE_METADATA_FREE_LOCAL_FALLBACK_COMPATIBLE",
        }
    return _review(base, "SATELLITE_RADIOMETRY_METADATA_NOT_RETAINED")


def _review(base: dict[str, Any], reason: str) -> dict[str, Any]:
    return {**base, "status": VALIDITY_REVIEW_REQUIRED, "recompute_required": True, "reason": reason}


def _is_fixed_commit(commit: str) -> bool:
    lowered = commit.lower()
    return any(full.startswith(lowered) if lowered else False for full in P0_FIXED_COMMITS)


def _is_known_vulnerable(commit: str) -> bool:
    lowered = commit.lower()
    return any(full.startswith(lowered) or lowered.startswith(full) for full in KNOWN_P0_VULNERABLE_COMMITS if lowered)


def _walk(value: Any) -> Iterable[tuple[str, Any]]:
    if isinstance(value, dict):
        for key, child in value.items():
            yield str(key).lower(), child
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def _first_value(documents: list[dict[str, Any]], keys: set[str]) -> Any:
    for document in documents:
        for key, value in _walk(document):
            if key in keys and value is not None:
                return value
    return None


def _first_text(documents: list[dict[str, Any]], keys: set[str]) -> str:
    value = _first_value(documents, keys)
    return str(value).strip() if value is not None else ""


def _all_text(documents: list[dict[str, Any]]) -> Iterable[str]:
    for document in documents:
        for key, value in _walk(document):
            yield key
            if isinstance(value, (str, int, float)) and not isinstance(value, bool):
                yield str(value)


def _radiometry_transforms(documents: list[dict[str, Any]]) -> list[dict[str, float]]:
    out: list[dict[str, float]] = []
    for document in documents:
        for key, value in _walk(document):
            if key not in {"radiometry", "band_radiometry", "raster:bands"}:
                continue
            candidates: list[Any]
            if isinstance(value, dict):
                candidates = list(value.values())
            elif isinstance(value, list):
                candidates = value
            else:
                continue
            for candidate in candidates:
                if not isinstance(candidate, dict):
                    continue
                try:
                    scale = float(candidate.get("scale", 1.0))
                    offset = float(candidate.get("offset", 0.0))
                except (TypeError, ValueError):
                    continue
                if math.isfinite(scale) and math.isfinite(offset):
                    out.append({"scale": scale, "offset": offset})
    return out


def _equivalent_to_legacy_scale(transform: dict[str, float]) -> bool:
    return math.isclose(transform["scale"], 0.0001, rel_tol=0.0, abs_tol=1e-12) and math.isclose(
        transform["offset"], 0.0, rel_tol=0.0, abs_tol=1e-12
    )
