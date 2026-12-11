"""Authoritative JPG legend contract regression tests."""
import copy
import json
import math
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from paddy_legend_contract import (
    CONTRACT_PATH,
    legend_contract,
    load_legend_contract,
    sld_text,
    validate_asset_legend,
)

ROOT = Path(__file__).resolve().parents[1]


class PaddyLegendContractTest(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((ROOT / 'deploy/paddy/manifest.json').read_text(encoding='utf-8'))
        self.previews = json.loads((ROOT / 'deploy/paddy/preview-manifest.json').read_text(encoding='utf-8'))
        self.contract, self.entries = load_legend_contract()
        self.assets = self.manifest['assets']

    def test_all_sixteen_assets_have_exact_manifest_preview_and_sld_parity(self):
        preview_index = {(item['year'], item['semanticKey']): item for item in self.previews['assets']}
        asset_index = {(item['year'], item['semanticKey']): item for item in self.assets}
        self.assertEqual(len(self.entries), 16)
        self.assertEqual(set(self.entries), set(asset_index))
        self.assertEqual(set(self.entries), set(preview_index))
        self.assertEqual(self.manifest['legendContract'], 'LEGEND_CONTRACT_V1')

        for key, asset in asset_index.items():
            style = (ROOT / 'deploy/paddy' / asset['styleFile']).read_bytes()
            validate_asset_legend(asset, style)
            legend = asset['legend']
            source = self.entries[key]
            self.assertEqual(legend['source_version'], preview_index[key]['checksumSha256'])
            self.assertEqual(legend['breaks'], source['breaks'])
            self.assertEqual(legend['labels'], source['labels'])
            self.assertEqual(legend['colors'], source['colors'])
            self.assertEqual([item['color'] for item in legend['legend_classes']], source['colors'])

    def test_every_entry_has_complete_scientific_metadata_and_explicit_nodata(self):
        for (year, semantic_key), source in self.entries.items():
            legend = legend_contract(year, semantic_key, source['displayName'])
            self.assertEqual(legend['semantic_key'], semantic_key)
            self.assertEqual(legend['year'], year)
            self.assertEqual(legend['applicable_years'], [year])
            self.assertEqual(legend['classification_type'], 'DISCRETE_INTERVALS')
            self.assertEqual(legend['legend_unit'], source['unit'])
            self.assertEqual(legend['source'], 'AUTHORITATIVE_JPG')
            self.assertRegex(legend['source_version'], r'^[0-9a-f]{64}$')
            self.assertEqual(legend['nodata_color'], '#FFFFFF')
            self.assertEqual(legend['nodata_label'], 'NoData')
            self.assertEqual(legend['nodata_rendering'], 'TRANSPARENT_WMS_WHITE_JPG')
            self.assertEqual(len(legend['legend_classes']), 4)

    def test_sld_interval_edges_match_the_authoritative_breaks(self):
        for key, source in self.entries.items():
            legend = legend_contract(*key, title=source['displayName'])
            entries = ET.fromstring(sld_text('test', legend)).findall(
                './/{http://www.opengis.net/sld}ColorMapEntry'
            )
            upper = [float(entry.attrib['quantity']) for entry in entries]
            first, second, third = source['breaks']
            for value, expected in (
                (first - 0.001, 0),
                (first, 1),
                (second, 2),
                (third, 2),
                (math.nextafter(third, math.inf), 3),
            ):
                actual = next(index for index, bound in enumerate(upper) if value < bound)
                self.assertEqual(actual, expected, (key, value))

    def test_missing_or_cross_year_legend_fails_closed(self):
        with self.assertRaises(ValueError):
            legend_contract(2023, 'yield')
        with self.assertRaises(ValueError):
            legend_contract(2024, 'grainProteinContent')
        with self.assertRaises(ValueError):
            legend_contract(2025, 'bootingLai')
        with self.assertRaises(ValueError):
            legend_contract(2026, 'grainQuality')

        broken = copy.deepcopy(self.contract)
        broken['entries'].pop()
        temporary = ROOT / '.runtime/paddy-legend-contract-invalid.json'
        temporary.parent.mkdir(parents=True, exist_ok=True)
        temporary.write_text(json.dumps(broken, ensure_ascii=False), encoding='utf-8')
        try:
            with self.assertRaises(ValueError):
                load_legend_contract(temporary)
        finally:
            temporary.unlink(missing_ok=True)

    def test_contract_rejects_manifest_or_style_drift(self):
        original = self.assets[0]
        style = (ROOT / 'deploy/paddy' / original['styleFile']).read_bytes()
        for fault in ('color', 'label', 'source_version', 'nodata', 'style'):
            asset = copy.deepcopy(original)
            changed_style = style
            if fault == 'color':
                asset['legend']['legend_classes'][0]['color'] = '#000000'
            elif fault == 'label':
                asset['legend']['labels'][0] = '<invalid'
            elif fault == 'source_version':
                asset['legend']['source_version'] = '0' * 64
            elif fault == 'nodata':
                asset['legend']['nodata_rendering'] = 'OPAQUE'
            else:
                changed_style = style.replace(b'intervals', b'ramp')
            with self.assertRaises(ValueError, msg=fault):
                validate_asset_legend(asset, changed_style)


if __name__ == '__main__':
    unittest.main()
