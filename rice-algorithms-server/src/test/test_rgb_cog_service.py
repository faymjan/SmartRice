"""rgb_cog_service 单元测试。

覆盖：
1) 合格 COG（EPSG:4326 + tiled + overviews）判定与「复用源路径、不写盘」跳过；
2) 非合格 TIFF 判定为需转换（不跑 GB 级全量重投影）；
3) 小样例真实转换（若本地存在 clip 样例）。

运行（仓库根 rice-algorithms-server）：
  $env:PYTHONPATH = "src"
  .\\.venv\\Scripts\\python.exe -m pytest src\\test\\test_rgb_cog_service.py -q
  # 无 pytest 时：
  .\\.venv\\Scripts\\python.exe src\\test\\test_rgb_cog_service.py
"""
from __future__ import annotations

import glob
import os
import tempfile
import time

import numpy as np
import rasterio
from rasterio.transform import Affine, from_origin

from service import rgb_cog_service as cog_svc

try:
    import pytest
except ImportError:  # 允许无 pytest 时直接 python 本文件跑关键断言
    pytest = None  # type: ignore

# 用户指定样例（SOURCE_CODE/数据）
_DATA_DIR = r"F:\SOURCE_CODE\Smart-Rice-Cultivation-Management-Cloud-Service-Platform\数据"
COG_4326 = os.path.join(_DATA_DIR, "20230802_RGB_transparent_mosaic_group1_cog_4326.tif")
RAW_UTM = os.path.join(_DATA_DIR, "20230802 RGB_transparent_mosaic_group1.tif")


def _skip_if(cond: bool, reason: str) -> bool:
    if not cond:
        return False
    if pytest is not None:
        pytest.skip(reason)
    print(f"SKIP: {reason}")
    return True


def _wait_done(cog_task_id: str, timeout: int = 300) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        st = cog_svc.get_status(cog_task_id)
        if st["status"] in ("success", "failed"):
            return st
        time.sleep(0.2)
    raise TimeoutError("COG 转换超时")


def _pick_small_tif() -> str | None:
    cands = glob.glob(
        r"D:\PROJECT_SELF\Smart-Rice-Cultivation-Management-Cloud-Service-Platform\数据\*clip*.tif"
    )
    cands = [c for c in cands if os.path.isfile(c)]
    if not cands:
        return None
    cands.sort(key=os.path.getsize)
    return cands[0]


def test_is_qualified_preview_cog_true_for_cog_4326():
    if _skip_if(not os.path.isfile(COG_4326), "缺少合格 COG 样例"):
        return
    assert cog_svc.is_qualified_preview_cog(COG_4326) is True
    with rasterio.open(COG_4326) as src:
        assert src.crs.to_epsg() == 4326
        assert src.is_tiled
        assert src.overviews(1)


def test_is_qualified_preview_cog_false_for_raw_utm():
    if _skip_if(not os.path.isfile(RAW_UTM), "缺少非 COG 样例"):
        return
    assert cog_svc.is_qualified_preview_cog(RAW_UTM) is False
    with rasterio.open(RAW_UTM) as src:
        assert src.crs.to_epsg() != 4326 or not src.is_tiled or not src.overviews(1)


def test_convert_cog_reuses_source_path_without_writing_output():
    """已是合格 COG：立刻 success，cog_path=源路径，不生成 output 副本。"""
    if _skip_if(not os.path.isfile(COG_4326), "缺少合格 COG 样例"):
        return
    out_dir = tempfile.mkdtemp(prefix="cog_reuse_")
    out = os.path.join(out_dir, "input_cog.tif")
    assert not os.path.exists(out)

    started = time.time()
    task = cog_svc.convert_cog(input_path=COG_4326, output_path=out)
    assert task.get("reused") is True
    st = _wait_done(task["cog_task_id"], timeout=30)
    elapsed = time.time() - started

    assert st["status"] == "success", st.get("error")
    assert elapsed < 30, f"复用应秒级完成，实际 {elapsed:.1f}s"
    result = st["result"]
    assert result["reused"] is True
    assert result["skipped_convert"] is True
    assert os.path.abspath(result["cog_path"]) == os.path.abspath(COG_4326)
    assert not os.path.exists(out), "复用源路径时不得写入/拷贝 output"
    assert "复用" in (st.get("message") or "")
    assert result["crs"] in ("EPSG:4326", "urn:ogc:def:crs:EPSG::4326")
    assert result["overviews"]


def test_raw_utm_is_not_qualified_and_must_convert():
    """非合格 TIFF：不得走复用；全量转换过久，此处只断言判定结果。"""
    if _skip_if(not os.path.isfile(RAW_UTM), "缺少非 COG 样例"):
        return
    assert cog_svc.is_qualified_preview_cog(RAW_UTM) is False
    with rasterio.open(RAW_UTM) as src:
        assert src.crs.to_epsg() == 32650
        assert src.is_tiled is False
        assert not src.overviews(1)


def test_status_unknown_raises():
    try:
        cog_svc.get_status("cog_not_exist")
        assert False, "应抛 LookupError"
    except LookupError:
        pass


def test_convert_cog_4326_tiled_with_overviews():
    src = _pick_small_tif()
    if _skip_if(not src, "未找到本地 *clip*.tif 小样例，跳过全量转换测"):
        return

    out_dir = tempfile.mkdtemp(prefix="cog_test_")
    out = os.path.join(out_dir, "input_cog.tif")

    cog_svc.BLOCK_HEIGHT = 64

    import logging

    gdal_records: list[str] = []
    handler = logging.Handler()
    handler.emit = lambda record: gdal_records.append(record.getMessage())
    gdal_logger = logging.getLogger("rasterio._env")
    gdal_logger.addHandler(handler)
    try:
        task = cog_svc.convert_cog(input_path=src, output_path=out)
        assert task.get("reused") is False
        st = _wait_done(task["cog_task_id"])
    finally:
        gdal_logger.removeHandler(handler)

    assert st["status"] == "success", f"转换失败: {st.get('error')}"
    result = st["result"]
    assert os.path.isfile(result["cog_path"])
    assert result.get("reused") is False
    assert not any("SRC_WINDOW" in m or "DST_WINDOW" in m for m in gdal_records), (
        f"reproject 不应使用 window 参数：{gdal_records}")

    assert result["crs"] in ("EPSG:4326", "urn:ogc:def:crs:EPSG::4326"), result["crs"]
    assert result["width"] > 0 and result["height"] > 0
    assert len(result["bbox"]) == 4
    west, south, east, north = result["bbox"]
    assert -180 <= west <= 180 and -90 <= south <= 90
    assert east > west and north > south
    assert result["overviews"], "COG 应包含 overviews"

    with rasterio.open(result["cog_path"]) as cog:
        assert cog.crs.to_epsg() == 4326, cog.crs
        assert cog.is_tiled, "应为 tiled"
        assert cog.block_shapes[0] == (256, 256), cog.block_shapes
        assert cog.overviews(1), "overviews 应存在"


def test_cog_runtime_deadline_is_bounded(monkeypatch):
    monkeypatch.setenv("RGB_COG_MAX_RUNTIME_SECONDS", "0")
    assert cog_svc._max_runtime_seconds() == 1.0
    monkeypatch.setenv("RGB_COG_MAX_RUNTIME_SECONDS", "999999")
    assert cog_svc._max_runtime_seconds() == 24 * 60 * 60.0
    monkeypatch.setenv("RGB_COG_MAX_RUNTIME_SECONDS", "invalid")
    assert cog_svc._max_runtime_seconds() == cog_svc.DEFAULT_MAX_RUNTIME_SECONDS


def test_failed_cog_partial_output_is_removed(tmp_path):
    partial = tmp_path / "partial.tif"
    partial.write_bytes(b"partial")
    cog_svc._remove_partial_output(str(partial))
    assert not partial.exists()


def test_cog_worker_timeout_fails_task_and_removes_partial(monkeypatch, tmp_path):
    class NeverEndingProcess:
        exitcode = None

        def __init__(self, **_kwargs):
            self.alive = False

        def start(self):
            self.alive = True

        def is_alive(self):
            return self.alive

        def terminate(self):
            self.alive = False

        def kill(self):
            self.alive = False

        def join(self, timeout=None):
            return None

    class EmptyQueue:
        def get(self, timeout=None):
            time.sleep(min(timeout or 0, 0.01))
            raise cog_svc.queue.Empty

        def cancel_join_thread(self):
            return None

        def close(self):
            return None

    class FakeContext:
        def Queue(self):
            return EmptyQueue()

        def Process(self, **kwargs):
            return NeverEndingProcess(**kwargs)

    source = tmp_path / "source.tif"
    source.write_bytes(b"source")
    partial = tmp_path / "partial.tif"
    partial.write_bytes(b"partial")
    task_id = cog_svc._new_task()
    monkeypatch.setattr(cog_svc, "is_qualified_preview_cog", lambda _path: False)
    monkeypatch.setattr(cog_svc, "_max_runtime_seconds", lambda: 0.02)
    monkeypatch.setattr(cog_svc.multiprocessing, "get_context", lambda _name: FakeContext())

    cog_svc._run(task_id, str(source), str(partial))

    status = cog_svc.get_status(task_id)
    assert status["status"] == "failed"
    assert "bounded deadline" in status["error"]
    assert status["error_class"] == "COG_TASK_TIMEOUT"
    assert not partial.exists()


def _write_fixture(path, *, crs="EPSG:32650", transform=None, count=1, dtype="uint16"):
    transform = transform or from_origin(500000, 3500000, 10, 10)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=32,
        height=32,
        count=count,
        dtype=dtype,
        crs=crs,
        transform=transform,
        tiled=True,
        blockxsize=16,
        blockysize=16,
    ) as dst:
        values = np.arange(32 * 32, dtype=dtype).reshape(32, 32)
        for band in range(1, count + 1):
            dst.write(values, band)


def test_valid_raster_contract_and_non_target_crs_are_accepted(tmp_path):
    source = tmp_path / "utm.tif"
    _write_fixture(source)
    metadata = cog_svc._validate_source_raster(str(source))
    assert metadata["source_crs"] == "EPSG:32650"
    assert metadata["source_width"] == 32
    assert metadata["source_height"] == 32
    assert metadata["bands"] == 1
    assert metadata["source_bytes"] > 0


def test_empty_and_non_raster_inputs_have_stable_classes(tmp_path):
    empty = tmp_path / "empty.tif"
    empty.write_bytes(b"")
    with pytest.raises(cog_svc.RasterInputError) as empty_error:
        cog_svc._validate_source_raster(str(empty))
    assert empty_error.value.error_class == "RASTER_FILE_EMPTY"

    corrupt = tmp_path / "corrupt.tif"
    corrupt.write_bytes(b"not-a-geotiff")
    with pytest.raises(cog_svc.RasterInputError) as corrupt_error:
        cog_svc._validate_source_raster(str(corrupt))
    assert corrupt_error.value.error_class == "RASTER_OPEN_FAILED"


def test_missing_crs_and_identity_geotransform_fail_closed(tmp_path):
    missing_crs = tmp_path / "missing-crs.tif"
    _write_fixture(missing_crs, crs=None)
    with pytest.raises(cog_svc.RasterInputError) as crs_error:
        cog_svc._validate_source_raster(str(missing_crs))
    assert crs_error.value.error_class == "RASTER_CRS_MISSING"

    identity = tmp_path / "identity.tif"
    _write_fixture(identity, transform=Affine.identity())
    with pytest.raises(cog_svc.RasterInputError) as transform_error:
        cog_svc._validate_source_raster(str(identity))
    assert transform_error.value.error_class == "RASTER_GEOTRANSFORM_INVALID"


def test_pixel_band_dtype_and_file_limits_are_bounded(monkeypatch, tmp_path):
    source = tmp_path / "bounded.tif"
    _write_fixture(source, count=2)

    monkeypatch.setenv("RGB_COG_MAX_SOURCE_PIXELS", "100")
    with pytest.raises(cog_svc.RasterInputError) as pixel_error:
        cog_svc._validate_source_raster(str(source))
    assert pixel_error.value.error_class == "RASTER_PIXEL_LIMIT_EXCEEDED"

    monkeypatch.delenv("RGB_COG_MAX_SOURCE_PIXELS")
    monkeypatch.setenv("RGB_COG_MAX_BANDS", "1")
    with pytest.raises(cog_svc.RasterInputError) as band_error:
        cog_svc._validate_source_raster(str(source))
    assert band_error.value.error_class == "RASTER_BAND_COUNT_UNSUPPORTED"

    monkeypatch.delenv("RGB_COG_MAX_BANDS")
    monkeypatch.setenv("RGB_COG_MAX_SOURCE_BYTES", "1")
    with pytest.raises(cog_svc.RasterInputError) as size_error:
        cog_svc._validate_source_raster(str(source))
    assert size_error.value.error_class == "RASTER_FILE_TOO_LARGE"

    unsupported = tmp_path / "complex.tif"
    _write_fixture(unsupported, dtype="complex64")
    monkeypatch.delenv("RGB_COG_MAX_SOURCE_BYTES")
    with pytest.raises(cog_svc.RasterInputError) as dtype_error:
        cog_svc._validate_source_raster(str(unsupported))
    assert dtype_error.value.error_class == "RASTER_DTYPE_UNSUPPORTED"


def test_truncated_tiff_cannot_be_reused_or_report_success(tmp_path):
    source = tmp_path / "truncated.tif"
    _write_fixture(source)
    original = source.read_bytes()
    source.write_bytes(original[: max(256, len(original) // 2)])

    assert cog_svc.is_qualified_preview_cog(str(source)) is False
    with pytest.raises(cog_svc.RasterInputError) as truncated_error:
        cog_svc._validate_source_raster(str(source))
    assert truncated_error.value.error_class in {"RASTER_OPEN_FAILED", "RASTER_READ_FAILED"}


def test_tiff_read_encoded_strip_is_classified_as_raster_read_failure():
    failure = RuntimeError("TIFFReadEncodedStrip() failed: IReadBlock failed")
    assert cog_svc._classify_exception(failure) == "RASTER_READ_FAILED"


def test_worker_failure_event_and_output_collision_contract(tmp_path):
    class Events:
        def __init__(self):
            self.items = []

        def put(self, item):
            self.items.append(item)

    corrupt = tmp_path / "corrupt.tif"
    corrupt.write_bytes(b"not-a-geotiff")
    events = Events()
    cog_svc._convert_in_subprocess(str(corrupt), str(tmp_path / "out.tif"), events)
    assert events.items[-1]["type"] == "failure"
    assert events.items[-1]["error_class"] == "RASTER_OPEN_FAILED"

    with pytest.raises(ValueError, match="不得覆盖"):
        cog_svc.convert_cog(input_path=str(corrupt), output_path=str(corrupt))


def test_generated_fixture_real_conversion_and_terminal_corrupt_failure(tmp_path):
    source = tmp_path / "valid-utm.tif"
    with rasterio.open(
        source,
        "w",
        driver="GTiff",
        width=1024,
        height=1024,
        count=1,
        dtype="uint16",
        crs="EPSG:32650",
        transform=from_origin(500000, 3500000, 10, 10),
        tiled=True,
        blockxsize=256,
        blockysize=256,
    ) as dst:
        dst.write(np.arange(1024 * 1024, dtype="uint16").reshape(1024, 1024), 1)

    output = tmp_path / "valid-4326-cog.tif"
    task = cog_svc.convert_cog(input_path=str(source), output_path=str(output))
    status = _wait_done(task["cog_task_id"], timeout=60)
    assert status["status"] == "success", status
    assert status["error_class"] is None
    assert output.is_file()
    with rasterio.open(output) as converted:
        assert converted.crs.to_epsg() == 4326
        assert converted.is_tiled
        assert converted.overviews(1)

    corrupt = tmp_path / "async-corrupt.tif"
    corrupt.write_bytes(b"II*\x00broken-directory")
    partial = tmp_path / "must-be-cleaned.tif"
    partial.write_bytes(b"partial")
    failed_task = cog_svc.convert_cog(input_path=str(corrupt), output_path=str(partial))
    failed_status = _wait_done(failed_task["cog_task_id"], timeout=30)
    assert failed_status["status"] == "failed"
    assert failed_status["error_class"] in {"RASTER_OPEN_FAILED", "RASTER_READ_FAILED"}
    assert not partial.exists()


if __name__ == "__main__":
    test_is_qualified_preview_cog_true_for_cog_4326()
    test_is_qualified_preview_cog_false_for_raw_utm()
    test_convert_cog_reuses_source_path_without_writing_output()
    test_raw_utm_is_not_qualified_and_must_convert()
    test_status_unknown_raises()
    test_convert_cog_4326_tiled_with_overviews()
    print("ALL PASSED")
