"""Display migration rejects conflicting units and preserves technical metadata."""
import copy
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('paddy_display_sync', Path(__file__).with_name('sync-paddy-display-local.py'))
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class DisplaySyncTest(unittest.TestCase):
    def test_alias_update_preserves_source_and_breakpoints(self):
        before = dict(unit='无量纲', displayLabel='拔节期 LAI', indicatorLabel='LAI',
                      source=dict(path='original.tif', sha256='unchanged'), growthStage='JOINTING',
                      legend=dict(legend_title='LAI', legend_unit='无量纲',
                                  legend_classes=[dict(min=2.34, max=3.45, color='#AAFF01')]))
        original = copy.deepcopy(before)
        asset = dict(year=2024, semanticKey='jointingLai', unit='m²/m²', displayLabel='拔节期叶面积指数')
        after = sync.revised_metadata(before, asset)
        self.assertEqual(before, original)
        self.assertEqual(after['unit'], 'm²/m²')
        self.assertEqual(after['legend']['legend_unit'], 'm²/m²')
        self.assertEqual(after['indicatorLabel'], asset['displayLabel'])
        self.assertEqual(after['source'], before['source'])
        self.assertEqual(after['growthStage'], before['growthStage'])
        self.assertEqual(after['legend']['legend_classes'], before['legend']['legend_classes'])
        self.assertEqual(sync.revised_metadata(after, asset), after)

    def test_conflicting_gpc_unit_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Conflicting source unit'):
            sync.revised_metadata(dict(unit='mg/kg'), dict(year=2026, semanticKey='grainProteinContent', unit='%'))

    def test_unknown_or_missing_source_unit_is_rejected(self):
        for unit in ('1', '', None, 'm²'):
            with self.subTest(unit=unit), self.assertRaises(ValueError):
                sync.revised_metadata(dict(unit=unit), dict(year=2025, semanticKey='tilleringLai', unit='m²/m²'))


if __name__ == '__main__':
    unittest.main()
