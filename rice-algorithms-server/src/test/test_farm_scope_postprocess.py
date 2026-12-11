from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

import numpy as np
import rasterio
from rasterio.transform import from_origin

from service.farm_scope_postprocess import (
    FarmScopePostprocessError,
    canonical_params,
    mask_prescription_raster,
)


def _write_fixture(path: Path) -> None:
    data = np.ones((10, 10), dtype=np.uint8) * 7
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=10,
        height=10,
        count=1,
        dtype=data.dtype,
        crs="EPSG:4326",
        transform=from_origin(0, 10, 1, 1),
    ) as dst:
        dst.write(data, 1)


def _params() -> dict:
    return {
        "threshold": 1.5,
        "_service_area_scope": {
            "serviceAreaCode": "SHANGHAI",
            "boundaryVersion": 3,
            "boundaryHash": "test-hash",
            "boundaryGeojson": {
                "type": "Polygon",
                "coordinates": [[[0, 0], [5, 0], [5, 10], [0, 10], [0, 0]]],
            },
        },
    }


class FarmScopePostprocessTest(unittest.TestCase):
    def test_larger_service_area_never_expands_source_grid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tif = Path(tmp) / "fertilizer_rgb.tif"
            _write_fixture(tif)
            params = _params()
            params['_service_area_scope']['boundaryGeojson']['coordinates'] = [
                [[-20, -20], [20, -20], [20, 20], [-20, 20], [-20, -20]]
            ]
            mask_prescription_raster(tif, params)
            with rasterio.open(tif) as src:
                self.assertEqual((src.width, src.height), (10, 10))
                self.assertEqual(src.transform, from_origin(0, 10, 1, 1))
                np.testing.assert_array_equal(src.read(1), np.full((10, 10), 7))

    def test_non_aligned_cutline_keeps_original_pixel_grid(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tif = Path(tmp) / "fertilizer_rgb.tif"
            _write_fixture(tif)
            params = _params()
            params['_service_area_scope']['boundaryGeojson']['coordinates'] = [
                [[0.2, 0.2], [5.2, 0.2], [5.2, 9.8], [0.2, 9.8], [0.2, 0.2]]
            ]
            mask_prescription_raster(tif, params)
            with rasterio.open(tif) as src:
                self.assertEqual(src.transform, from_origin(0, 10, 1, 1))
                self.assertEqual((src.width, src.height), (6, 10))
                self.assertTrue(np.all(src.read(1)[:, 5] == 0))

    def test_disjoint_scope_fails_without_replacing_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tif = Path(tmp) / "fertilizer_rgb.tif"
            _write_fixture(tif)
            before = tif.read_bytes()
            params = _params()
            params['_service_area_scope']['boundaryGeojson']['coordinates'] = [
                [[20, 20], [30, 20], [30, 30], [20, 30], [20, 20]]
            ]
            with self.assertRaisesRegex(FarmScopePostprocessError, 'INTERSECTION_INVALID'):
                mask_prescription_raster(tif, params)
            self.assertEqual(tif.read_bytes(), before)

    def test_mask_crops_valid_pixels_to_authorized_farm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tif = Path(tmp) / "fertilizer_rgb.tif"
            _write_fixture(tif)
            evidence = mask_prescription_raster(tif, _params())

            with rasterio.open(tif) as src:
                values = src.read(1, masked=True)
                self.assertGreaterEqual(src.bounds.left, 0)
                self.assertLessEqual(src.bounds.right, 5)
                self.assertGreater(values.compressed().size, 0)
                self.assertEqual(set(values.compressed().tolist()), {7})
                self.assertEqual(src.nodata, 0)
            self.assertEqual(evidence["effectiveDataPolicy"], "GDAL_CUTLINE_OUTSIDE_NODATA")
            self.assertEqual(evidence["boundaryHash"], "test-hash")

    def test_scope_metadata_is_not_forwarded_to_scientific_algorithm(self) -> None:
        self.assertEqual(canonical_params(_params()), {"threshold": 1.5})

    def test_missing_scope_metadata_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tif = Path(tmp) / "fertilizer_rgb.tif"
            _write_fixture(tif)
            with self.assertRaisesRegex(FarmScopePostprocessError, "SERVICE_AREA_SCOPE_METADATA_REQUIRED"):
                mask_prescription_raster(tif, {})


if __name__ == "__main__":
    unittest.main()
