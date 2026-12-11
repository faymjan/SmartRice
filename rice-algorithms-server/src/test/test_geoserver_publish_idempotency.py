from contextlib import nullcontext
from pathlib import Path
import sys
from unittest.mock import Mock, patch


SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))

from client.geoserver_client import GeoServerClient
from config.application_settings import GeoServerSettings
from model.geoserver_params import LegendStyleSpec, WmsPublishRequest


def config():
    return GeoServerSettings(
        enabled=True,
        base_url="http://geoserver:8080/geoserver",
        user="app",
        password="not-logged",
        workspace="rice_algorithm_server",
        timeout_sec=5,
    )


def test_complete_publish_is_reused_without_destructive_delete(tmp_path):
    raster = tmp_path / "input.tif"
    raster.write_bytes(b"II*")
    service = GeoServerClient(config())
    http = Mock()
    request = WmsPublishRequest(
        publish_id="44",
        file_path=str(raster),
        name_prefix="rgb_rx",
        legend=LegendStyleSpec(kind="zones", style_name="rgb_rx_style_44"),
    )
    with (
        patch.object(service, "_client", return_value=nullcontext(http)),
        patch.object(service, "ensure_workspace"),
        patch.object(service, "_published_resource_ready", return_value=True),
        patch.object(service, "_get_coverage_lat_lon_bbox", return_value=[121, 31, 122, 32]),
        patch.object(service, "_ensure_layer_enabled"),
        patch.object(service, "_upload_style") as upload_style,
        patch.object(service, "_set_layer_default_style"),
        patch.object(service, "_delete_coverage_store") as delete_store,
        patch.object(service, "_upload_geotiff_file") as upload,
    ):
        result = service.publish_raster(request)
    delete_store.assert_not_called()
    upload.assert_not_called()
    upload_style.assert_called_once()
    assert result["publish_state"]["status"] == "succeeded"
    assert result["geoserver"]["wms_getmap_layers"] == "rice_algorithm_server:rgb_rx_44"


def test_partial_publish_failure_is_cleaned_and_never_marked_success(tmp_path):
    raster = tmp_path / "input.tif"
    raster.write_bytes(b"II*")
    service = GeoServerClient(config())
    http = Mock()
    request = WmsPublishRequest(
        publish_id="45",
        file_path=str(raster),
        name_prefix="rgb_rx",
        legend=LegendStyleSpec(kind="zones", style_name="rgb_rx_style_45"),
    )
    with (
        patch.object(service, "_client", return_value=nullcontext(http)),
        patch.object(service, "ensure_workspace"),
        patch.object(service, "_published_resource_ready", return_value=False),
        patch.object(service, "_delete_style"),
        patch.object(service, "_delete_coverage_store") as delete_store,
        patch.object(service, "_upload_geotiff_file", side_effect=RuntimeError("refused")),
    ):
        try:
            service.publish_raster(request)
        except RuntimeError as failure:
            assert str(failure) == "refused"
        else:
            raise AssertionError("partial publish unexpectedly succeeded")
    assert delete_store.call_count == 2
    assert delete_store.call_args.kwargs["best_effort"] is True
