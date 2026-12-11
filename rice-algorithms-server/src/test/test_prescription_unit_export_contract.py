"""Unit/display and DJI packaging regression, independent of algorithm execution."""
import zipfile
from unittest.mock import patch

import numpy as np

from common.uav_legend import build_legend_config_from_result_snapshot, legend_style_spec_from_uav_legend
from client.geoserver_client import build_raster_sld
from service.uav_busi_artifacts import prepare_fertilizer_thematic_display
from service.uav_busi_wms_service import _legend_for_publish


def test_canonical_internal_rates_drive_all_five_wms_and_ui_zones():
    machine = [10, 12, 14, 16, 18]
    internal = [150, 180, 210, 240, 270]
    stats = {'level_rates': machine, 'dose_control': {
        'actual_execution': {'level_rates_kg_ha': internal}}}
    cfg = build_legend_config_from_result_snapshot(stats)
    assert cfg['level_rates'] == internal
    assert len(cfg['zones']) == 5
    spec, snapshot = _legend_for_publish(style_name='test', response_data={'stats': stats})
    assert [z['rate'] for z in snapshot['zones']] == internal
    assert all(z['unit'] == 'kg/ha' for z in snapshot['zones'])
    sld = build_raster_sld(legend=spec, layer_name='test')
    for midpoint in [165, 195, 225, 255]:
        assert f'quantity="{midpoint}"' in sld
    assert sld.count('ColorMapEntry') == 7  # five business levels + two transparent technical entries
    assert stats['level_rates'] == machine  # no canonical result mutation


def test_internal_thematic_unit_is_not_multiplied_twice():
    source = np.array([[150., 225.]], dtype=np.float32)
    display, _ = prepare_fertilizer_thematic_display(source, source_unit='kg product/ha')
    np.testing.assert_array_equal(display, source)
    legacy, _ = prepare_fertilizer_thematic_display(source / 15)
    np.testing.assert_array_equal(legacy, source)


def test_bundle_retains_verbatim_authoritative_dji_layout(tmp_path):
    from service import rgb_algorithm_service as svc
    output = tmp_path / 'output'
    output.mkdir()
    (output / 'fertilizer_rgb.tif').write_bytes(b'primary-test-fixture')
    official = {'DJI/RX/rice.tif': b'machine-test-fixture',
                'DJI/RX/rice.tfw': b'georeference', 'DJI/RX/rice.prj': b'projection'}
    with zipfile.ZipFile(output / 'prescription_machine.zip', 'w') as z:
        for name, content in official.items(): z.writestr(name, content)
    result = svc.resolve_download_zip_path(str(output))
    with zipfile.ZipFile(result) as z:
        assert not any(name.endswith('.zip') for name in z.namelist())
        for name, content in official.items(): assert z.read(name) == content
