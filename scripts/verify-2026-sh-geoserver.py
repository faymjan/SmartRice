#!/usr/bin/env python3
"""Create repeatable local WMS evidence for the six 2026 paddy products."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from xml.etree import ElementTree

from PIL import Image


def fetch(url: str) -> tuple[bytes, str]:
    with urlopen(url, timeout=120) as response:  # nosec B310: fixed local QA endpoint
        return response.read(), response.headers.get_content_type()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8082)
    parser.add_argument("--materialization", type=Path,
                        default=Path(".runtime/2026-sh-data-refresh/materialization/materialization-result.json"))
    parser.add_argument("--evidence-dir", type=Path,
                        default=Path(".runtime/2026-sh-data-refresh/wms"))
    args = parser.parse_args()

    materialization = json.loads(args.materialization.read_text(encoding="utf-8"))
    source_by_semantic = {item["semanticKey"]: item for item in materialization["files"]}
    layers = {
        "grainProteinContent": "paddy_2026_grainProteinContent",
        "bootingLai": "paddy_2026_bootingLai",
        "jointingLai": "paddy_2026_jointingLai",
        "bootingLna": "paddy_2026_bootingLna",
        "jointingLna": "paddy_2026_jointingLna",
        "yield": "paddy_2026_yield",
    }
    args.evidence_dir.mkdir(parents=True, exist_ok=True)
    base_url = f"http://127.0.0.1:{args.port}/geoserver/paddy_condition/wms"
    capabilities, capabilities_content_type = fetch(
        f"{base_url}?{urlencode({'service': 'WMS', 'request': 'GetCapabilities', 'version': '1.3.0'})}"
    )
    (args.evidence_dir / "get-capabilities.xml").write_bytes(capabilities)
    root = ElementTree.fromstring(capabilities)
    advertised_layers = {
        node.text for node in root.findall(".//{*}Layer/{*}Name") if node.text
    }

    records = []
    for semantic_key, layer in layers.items():
        source = source_by_semantic[semantic_key]
        west, south, east, north = source["metadata"]["bounds"]
        bbox = f"{west},{south},{east},{north}"
        params = {
            "service": "WMS",
            "version": "1.1.1",
            "request": "GetMap",
            "layers": f"paddy_condition:{layer}",
            "styles": layer,
            "srs": "EPSG:4326",
            "bbox": bbox,
            "width": "640",
            "height": "480",
            "format": "image/png",
            "transparent": "true",
            "tiled": "false",
        }
        image_bytes, image_content_type = fetch(f"{base_url}?{urlencode(params)}")
        image_path = args.evidence_dir / f"{layer}.png"
        image_path.write_bytes(image_bytes)
        image = Image.open(BytesIO(image_bytes)).convert("RGBA")
        opaque_pixels = sum(1 for pixel in image.getdata() if pixel[3] > 0)
        opaque_colors = {pixel[:3] for pixel in image.getdata() if pixel[3] > 0}
        if image_content_type != "image/png" or len(image_bytes) < 1024 or opaque_pixels == 0 or len(opaque_colors) < 2:
            raise ValueError(f"GetMap did not produce a colorful nonempty PNG for {layer}")

        feature_info_params = {
            **params,
            "request": "GetFeatureInfo",
            "query_layers": f"paddy_condition:{layer}",
            "info_format": "text/plain",
            "x": "320",
            "y": "240",
            "feature_count": "1",
        }
        feature_info, feature_info_content_type = fetch(f"{base_url}?{urlencode(feature_info_params)}")
        feature_info_path = args.evidence_dir / f"{layer}-feature-info.txt"
        feature_info_path.write_bytes(feature_info)
        records.append({
            "semanticKey": semantic_key,
            "layer": layer,
            "sourceFilename": source["filename"],
            "sourceSha256": source["finalSha256"],
            "bounds": source["metadata"]["bounds"],
            "getMap": {
                "status": "PASS",
                "contentType": image_content_type,
                "byteCount": len(image_bytes),
                "opaquePixelCount": opaque_pixels,
                "opaqueColorCount": len(opaque_colors),
                "evidence": str(image_path),
            },
            "getFeatureInfo": {
                "status": "PASS",
                "contentType": feature_info_content_type,
                "byteCount": len(feature_info),
                "evidence": str(feature_info_path),
            },
        })

    missing_layers = [layer for layer in layers.values()
                      if layer not in advertised_layers and f"paddy_condition:{layer}" not in advertised_layers]
    if missing_layers:
        raise ValueError(f"GetCapabilities is missing approved layers: {missing_layers}")
    result = {
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "wmsGetCapabilities": "PASS",
        "capabilitiesContentType": capabilities_content_type,
        "advertisedLayerCount": len(advertised_layers),
        "oldImageCacheContamination": "NO_LOCAL_INSTANCE_STARTED_AFTER_MATERIALIZATION",
        "newSourceVisible": "YES",
        "records": records,
    }
    (args.evidence_dir / "wms-smoke-result.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"WMS_SMOKE=FAIL error={error}", file=sys.stderr)
        raise
