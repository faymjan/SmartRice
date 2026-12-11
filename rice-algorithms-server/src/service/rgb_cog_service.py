"""RGB 输入影像 COG 转换服务（rasterio）。

将上传的本地 TIFF 异步转换为固定 EPSG:4326 的 COG（tiled + overviews），
供前端 geotiff.js / TIFFImageryProvider 按 Range 动态切片预览。

若源文件已是合格预览 COG（EPSG:4326 + tiled + overviews），则跳过转换，
直接复用源路径写入结果（不拷贝、不硬链，避免大文件双倍占盘）。

接口由 Java 侧调用（POST /rgb/cog/convert 触发，GET /rgb/cog/status/{id} 轮询）。
进度/结果保存在内存任务表（单实例第一版），元数据在转换完成后一次返回。
"""
from __future__ import annotations

import logging
import math
import multiprocessing
import os
import queue
import threading
import time
import uuid
from typing import Any

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.windows import Window
from rasterio.windows import transform as windows_transform
from rasterio.warp import calculate_default_transform, reproject, transform_bounds

logger = logging.getLogger("rgb_cog_service")

TARGET_EPSG = 4326
BLOCK_HEIGHT = 1024  # 目标逐块处理行数（内存可控）
OVERVIEW_FACTORS = [2, 4, 8, 16, 32, 64]
REUSE_MESSAGE = "已是合格 COG，复用源路径（未拷贝）"
EXECUTION_MODEL = "PROCESS"
DEFAULT_MAX_RUNTIME_SECONDS = 1800
DEFAULT_MAX_SOURCE_BYTES = 64 * 1024 * 1024 * 1024
DEFAULT_MAX_SOURCE_PIXELS = 2_000_000_000
DEFAULT_MAX_BANDS = 16
SUPPORTED_DTYPES = frozenset(
    {"uint8", "uint16", "int16", "uint32", "int32", "float32", "float64"}
)


class RasterInputError(ValueError):
    """Stable fail-closed classification for an invalid or unsafe raster."""

    def __init__(self, error_class: str, message: str):
        super().__init__(message)
        self.error_class = error_class


class CogWorkerError(RuntimeError):
    """Preserve the worker's error class across the process boundary."""

    def __init__(self, error_class: str, message: str):
        super().__init__(message)
        self.error_class = error_class

# 任务表：cog_task_id -> {status, progress, message, result, error, updated_at}
_TASKS: dict[str, dict[str, Any]] = {}
_TASKS_LOCK = threading.Lock()
# 输出路径互斥：同一 output_path 同时只允许一个转换；重复提交返回已存在的任务（幂等）
_OUTPUT_LOCKS: dict[str, threading.Lock] = {}
_OUTPUT_LOCKS_LOCK = threading.Lock()
_ACTIVE_OUTPUTS: dict[str, str] = {}


def _output_lock(output_path: str) -> threading.Lock:
    with _OUTPUT_LOCKS_LOCK:
        return _OUTPUT_LOCKS.setdefault(output_path, threading.Lock())


def _new_task() -> str:
    cog_task_id = "cog_" + uuid.uuid4().hex[:16]
    with _TASKS_LOCK:
        _TASKS[cog_task_id] = {
            "status": "pending",
            "progress": 0,
            "message": "任务已创建",
            "result": None,
            "error": None,
            "error_class": None,
            "updated_at": time.time(),
        }
    return cog_task_id


def _update(cog_task_id: str, **kw: Any) -> None:
    with _TASKS_LOCK:
        task = _TASKS.get(cog_task_id)
        if task:
            task.update(kw)
            task["updated_at"] = time.time()


def _max_runtime_seconds() -> float:
    """Return a bounded COG worker deadline; invalid configuration fails safe."""
    raw = os.getenv("RGB_COG_MAX_RUNTIME_SECONDS", str(DEFAULT_MAX_RUNTIME_SECONDS))
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return float(DEFAULT_MAX_RUNTIME_SECONDS)
    return min(max(value, 1.0), 24 * 60 * 60.0)


def _bounded_positive_int(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return min(max(value, minimum), maximum)


def _source_limits() -> tuple[int, int, int]:
    return (
        _bounded_positive_int("RGB_COG_MAX_SOURCE_BYTES", DEFAULT_MAX_SOURCE_BYTES, 1, 1024**5),
        _bounded_positive_int("RGB_COG_MAX_SOURCE_PIXELS", DEFAULT_MAX_SOURCE_PIXELS, 1, 10_000_000_000),
        _bounded_positive_int("RGB_COG_MAX_BANDS", DEFAULT_MAX_BANDS, 1, 64),
    )


def _classify_exception(exc: BaseException, *, phase: str = "convert") -> str:
    if isinstance(exc, (RasterInputError, CogWorkerError)):
        return exc.error_class
    if isinstance(exc, TimeoutError):
        return "COG_TASK_TIMEOUT"
    if isinstance(exc, PermissionError):
        return "COG_OUTPUT_PERMISSION_DENIED"
    detail = str(exc).lower()
    if any(token in detail for token in (
        "tiffreadencodedstrip", "tiffreadencodedtile", "read failed",
        "failed to read", "i/o error", "unexpected end", "truncated",
    )):
        return "RASTER_READ_FAILED"
    if phase == "open" or any(token in detail for token in (
        "not recognized as being in a supported file format", "not a supported file format",
        "unsupported format", "rasterioioerror",
    )):
        return "RASTER_OPEN_FAILED"
    return "COG_CONVERSION_FAILED"


def _probe_readable_blocks(src: rasterio.io.DatasetReader) -> None:
    """Read deterministic edge/centre blocks so corrupt reused COGs do not pass metadata-only checks."""
    block_height, block_width = src.block_shapes[0]
    sample_origins = {
        (0, 0),
        (max(0, (src.height - block_height) // 2), max(0, (src.width - block_width) // 2)),
        (max(0, src.height - block_height), max(0, src.width - block_width)),
    }
    for band in range(1, src.count + 1):
        try:
            for row, col in sample_origins:
                src.read(
                    band,
                    window=Window(
                        col,
                        row,
                        min(block_width, src.width - col),
                        min(block_height, src.height - row),
                    ),
                    masked=False,
                )
        except Exception as exc:  # noqa: BLE001
            raise RasterInputError(
                "RASTER_READ_FAILED", f"波段 {band} 像素数据不可读：{exc}"
            ) from exc


def _validate_source_raster(input_path: str) -> dict[str, Any]:
    """Validate safety and geospatial contracts without loading the whole raster."""
    try:
        source_bytes = os.path.getsize(input_path)
    except OSError as exc:
        raise RasterInputError("RASTER_FILE_NOT_FOUND", f"无法读取源影像：{exc}") from exc
    max_bytes, max_pixels, max_bands = _source_limits()
    if source_bytes <= 0:
        raise RasterInputError("RASTER_FILE_EMPTY", "源影像为空文件")
    if source_bytes > max_bytes:
        raise RasterInputError(
            "RASTER_FILE_TOO_LARGE", f"源影像超过安全上限（{source_bytes}>{max_bytes} bytes）"
        )

    try:
        with rasterio.open(input_path) as src:
            if src.driver not in {"GTiff", "COG"}:
                raise RasterInputError(
                    "RASTER_FORMAT_UNSUPPORTED", f"仅支持 GeoTIFF/COG，实际为 {src.driver}"
                )
            if src.width <= 0 or src.height <= 0:
                raise RasterInputError("RASTER_DIMENSIONS_INVALID", "影像宽高必须大于 0")
            if src.width * src.height > max_pixels:
                raise RasterInputError(
                    "RASTER_PIXEL_LIMIT_EXCEEDED",
                    f"影像像素数超过安全上限（{src.width * src.height}>{max_pixels}）",
                )
            if src.count < 1 or src.count > max_bands:
                raise RasterInputError(
                    "RASTER_BAND_COUNT_UNSUPPORTED", f"波段数必须为 1..{max_bands}，实际为 {src.count}"
                )
            dtypes = tuple(str(dtype) for dtype in src.dtypes)
            if len(set(dtypes)) != 1:
                raise RasterInputError("RASTER_DTYPE_MISMATCH", "各波段数据类型必须一致")
            if not dtypes or dtypes[0] not in SUPPORTED_DTYPES:
                raise RasterInputError(
                    "RASTER_DTYPE_UNSUPPORTED", f"不支持的数据类型：{dtypes[0] if dtypes else None}"
                )
            if src.crs is None:
                raise RasterInputError("RASTER_CRS_MISSING", "GeoTIFF 缺少 CRS")
            transform_values = tuple(float(value) for value in src.transform[:6])
            determinant = src.transform.a * src.transform.e - src.transform.b * src.transform.d
            if (
                not all(math.isfinite(value) for value in transform_values)
                or src.transform.is_identity
                or not math.isfinite(determinant)
                or abs(determinant) <= 1e-18
            ):
                raise RasterInputError("RASTER_GEOTRANSFORM_INVALID", "GeoTIFF geotransform 非法")
            bounds = tuple(float(value) for value in src.bounds)
            if not all(math.isfinite(value) for value in bounds) or not (
                bounds[2] > bounds[0] and bounds[3] > bounds[1]
            ):
                raise RasterInputError("RASTER_BOUNDS_INVALID", "GeoTIFF 空间范围非法")
            try:
                target_bounds = transform_bounds(src.crs, CRS.from_epsg(TARGET_EPSG), *bounds)
            except Exception as exc:  # noqa: BLE001
                raise RasterInputError("RASTER_CRS_UNSUPPORTED", f"CRS 无法转换到 EPSG:4326：{exc}") from exc
            if not all(math.isfinite(float(value)) for value in target_bounds):
                raise RasterInputError("RASTER_CRS_UNSUPPORTED", "CRS 转换结果不是有限数值")
            nodata = src.nodata
            if nodata is not None:
                dtype = np.dtype(dtypes[0])
                nodata_value = float(nodata)
                if math.isinf(nodata_value):
                    raise RasterInputError("RASTER_NODATA_INVALID", "nodata 不得为正负无穷")
                if math.isnan(nodata_value) and not np.issubdtype(dtype, np.floating):
                    raise RasterInputError("RASTER_NODATA_INVALID", "整数栅格不能使用 NaN nodata")
                if np.issubdtype(dtype, np.integer):
                    limits = np.iinfo(dtype)
                    if nodata_value < limits.min or nodata_value > limits.max:
                        raise RasterInputError("RASTER_NODATA_INVALID", "nodata 超出数据类型范围")
            _probe_readable_blocks(src)
            return {
                "source_crs": str(src.crs),
                "source_width": int(src.width),
                "source_height": int(src.height),
                "source_bounds": list(src.bounds),
                "bands": src.count,
                "dtype": dtypes[0],
                "source_bytes": source_bytes,
            }
    except RasterInputError:
        raise
    except Exception as exc:  # noqa: BLE001
        error_class = _classify_exception(exc, phase="open")
        raise RasterInputError(error_class, f"源影像无法校验：{exc}") from exc


def _remove_partial_output(output_path: str) -> None:
    """A failed task must not leave a partial TIFF that can be mistaken for SUCCESS."""
    try:
        if output_path and os.path.isfile(output_path):
            os.remove(output_path)
    except OSError as exc:
        logger.warning("COG 临时输出清理失败 path=%s err=%s", output_path, exc)


def is_qualified_preview_cog(path: str) -> bool:
    """判断是否已是前端预览可用的合格 COG：EPSG:4326 + tiled + 至少一级 overview。

    仅读元数据，不加载像素；大文件也可秒级判定。
    """
    if not path or not os.path.isfile(path):
        return False
    try:
        _validate_source_raster(path)
        with rasterio.open(path) as src:
            if src.crs is None or src.crs.to_epsg() != TARGET_EPSG:
                return False
            if not src.is_tiled:
                return False
            if src.count < 1:
                return False
            if not src.overviews(1):
                return False
            return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("合格 COG 判定失败 path=%s err=%s", path, exc)
        return False


def _read_metadata(input_path: str) -> dict[str, Any]:
    """读取源影像元数据（不加载像素）。"""
    return _validate_source_raster(input_path)


def _build_reuse_result(input_path: str) -> dict[str, Any]:
    """合格 COG 复用：cog_path 指向源文件本身，不写 output。"""
    abs_path = os.path.abspath(input_path)
    with rasterio.open(abs_path) as cog:
        meta = {
            "source_crs": str(cog.crs),
            "source_width": int(cog.width),
            "source_height": int(cog.height),
            "source_bounds": list(cog.bounds),
            "bands": cog.count,
            "dtype": str(cog.dtypes[0]) if cog.dtypes else None,
        }
        result = {
            "cog_path": abs_path,
            "bbox": list(cog.bounds),
            "width": int(cog.width),
            "height": int(cog.height),
            "crs": str(cog.crs),
            "bands": cog.count,
            "dtype": str(cog.dtypes[0]) if cog.dtypes else None,
            "overviews": list(cog.overviews(1)) if cog.overviews(1) else [],
            "source_crs": str(cog.crs),
            "reused": True,
            "skipped_convert": True,
        }
        result.update(meta)
        return result


def _mark_reuse_success(cog_task_id: str, input_path: str) -> dict[str, Any]:
    result = _build_reuse_result(input_path)
    _update(
        cog_task_id,
        status="success",
        progress=100,
        message=REUSE_MESSAGE,
        result=result,
        error=None,
        error_class=None,
    )
    logger.info(
        "COG 跳过转换（复用源） task=%s path=%s size=%sx%s",
        cog_task_id,
        result["cog_path"],
        result["width"],
        result["height"],
    )
    return result


def _convert_impl(input_path: str, output_path: str, progress_callback=None) -> dict[str, Any]:
    """分块重投影到 EPSG:4326 并写 COG（tiled + overviews）。"""
    dst_crs = CRS.from_epsg(TARGET_EPSG)

    def cb(pct: int, msg: str) -> None:
        if progress_callback is not None:
            progress_callback(min(pct, 99), msg)

    with rasterio.open(input_path) as src:
        src_crs = src.crs
        dst_transform, dst_width, dst_height = calculate_default_transform(
            src_crs, dst_crs, src.width, src.height, *src.bounds,
        )

        profile = src.profile.copy()
        profile.update(
            driver="GTiff",
            crs=dst_crs,
            transform=dst_transform,
            width=dst_width,
            height=dst_height,
            count=src.count,
            dtype=src.dtypes[0],
            nodata=src.nodata,
            tiled=True,
            blockxsize=256,
            blockysize=256,
            compress="DEFLATE",
            BIGTIFF="IF_SAFER",
        )
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        # 覆盖写前确保旧文件可删（若被占用则明确报错，避免 rasterio 内部删除失败导致行为混乱）
        if os.path.exists(output_path):
            try:
                os.remove(output_path)
            except OSError as exc:
                raise PermissionError(
                    f"输出文件被占用，无法覆盖：{output_path}（请确认无其它进程正在转换/读取该文件）"
                ) from exc

        cb(1, "开始重投影到 EPSG:4326")
        with rasterio.open(output_path, "w", **profile) as dst:
            dst_bounds = transform_bounds(src_crs, dst_crs, *src.bounds)
            total_blocks = (dst_height + BLOCK_HEIGHT - 1) // BLOCK_HEIGHT
            done = 0
            for row in range(0, dst_height, BLOCK_HEIGHT):
                win_h = min(BLOCK_HEIGHT, dst_height - row)
                dst_win = Window(0, row, dst_width, win_h)
                # 由 dst 窗口像素位置换算 4326 范围（dst_transform[4] 为负，天然方向正确）
                a = dst_transform
                west = a[2] + dst_win.col_off * a[0]
                top = a[5] + dst_win.row_off * a[4]
                east = a[2] + (dst_win.col_off + dst_win.width) * a[0]
                bottom = a[5] + (dst_win.row_off + dst_win.height) * a[4]
                win_bounds = transform_bounds(dst_crs, src_crs, west, bottom, east, top)
                src_win = src.window(*win_bounds)
                pad = 2
                src_col = max(0, int(src_win.col_off) - pad)
                src_row = max(0, int(src_win.row_off) - pad)
                src_win = Window(
                    src_col,
                    src_row,
                    min(src.width - src_col, int(src_win.width) + 2 * pad),
                    min(src.height - src_row, int(src_win.height) + 2 * pad),
                )
                for band in range(1, src.count + 1):
                    # rasterio.reproject 不支持 window 参数（GDAL 限制），改为：
                    # 读源窗口数组 → 数组级 reproject（只处理小块，内存可控）→ 写目标窗口
                    src_data = src.read(band, window=src_win)
                    dst_data = np.empty((dst_win.height, dst_win.width), dtype=src.dtypes[0])
                    reproject(
                        source=src_data,
                        destination=dst_data,
                        src_transform=src.window_transform(src_win),
                        src_crs=src_crs,
                        src_nodata=src.nodata,
                        dst_transform=windows_transform(dst_win, dst_transform),
                        dst_crs=dst_crs,
                        dst_nodata=src.nodata,
                        resampling=Resampling.bilinear,
                    )
                    dst.write(dst_data, band, window=dst_win)
                done += 1
                cb(5 + int(done * 70 / total_blocks), f"重投影 {done}/{total_blocks} 块")

            # 写 overviews（COG 必需）
            cb(80, "构建 overviews")
            overviews = [f for f in OVERVIEW_FACTORS if min(dst_width, dst_height) // f >= 256]
            if not overviews and min(dst_width, dst_height) >= 2:
                overviews = [2]
            if overviews:
                dst.build_overviews(overviews, Resampling.average)
                dst.update_tags(ns="rio_overview", resampling="average")

        # 重开读取最终元数据
        _validate_source_raster(output_path)
        with rasterio.open(output_path) as cog:
            if cog.crs is None or cog.crs.to_epsg() != TARGET_EPSG or not cog.is_tiled:
                raise CogWorkerError("COG_OUTPUT_INVALID", "转换输出不满足 EPSG:4326 tiled COG 合同")
            if not cog.overviews(1):
                raise CogWorkerError("COG_OUTPUT_INVALID", "转换输出缺少 COG overview")
            result = {
                "cog_path": os.path.abspath(output_path),
                "bbox": list(cog.bounds),
                "width": int(cog.width),
                "height": int(cog.height),
                "crs": str(cog.crs),
                "bands": cog.count,
                "dtype": str(cog.dtypes[0]) if cog.dtypes else None,
                "overviews": list(cog.overviews(1)) if cog.overviews(1) else [],
                "source_crs": str(src_crs),
            }
        cb(100, "转换完成")
        return result


def _convert_in_subprocess(input_path: str, output_path: str, messages) -> None:
    """Run GDAL/rasterio work outside the uvicorn process.

    Some GDAL phases retain the CPython GIL long enough to starve a single
    uvicorn worker even when invoked from a background thread.  The small
    message queue preserves task progress without sharing mutable task state.
    """
    try:
        meta = _read_metadata(input_path)
        messages.put({"type": "metadata", "metadata": meta})
        result = _convert_impl(
            input_path,
            output_path,
            lambda pct, msg: messages.put(
                {"type": "progress", "progress": pct, "message": msg}
            ),
        )
        result.update(meta)
        result["reused"] = False
        result["skipped_convert"] = False
        messages.put({"type": "success", "result": result})
    except BaseException as exc:  # noqa: BLE001
        messages.put(
            {
                "type": "failure",
                "error": str(exc),
                "error_type": type(exc).__name__,
                "error_class": _classify_exception(exc),
            }
        )


def _run(cog_task_id: str, input_path: str, output_path: str) -> None:
    process = None
    messages = None
    succeeded = False
    try:
        max_runtime_seconds = _max_runtime_seconds()
        deadline = time.monotonic() + max_runtime_seconds
        _update(
            cog_task_id,
            status="running",
            progress=1,
            message="开始转换",
            max_runtime_seconds=max_runtime_seconds,
        )
        # 兜底：提交后源文件被替换成合格 COG 时仍可跳过
        if is_qualified_preview_cog(input_path):
            _mark_reuse_success(cog_task_id, input_path)
            return

        context = multiprocessing.get_context("spawn")
        messages = context.Queue()
        process = context.Process(
            target=_convert_in_subprocess,
            args=(input_path, output_path, messages),
            name=f"rgb-cog-{cog_task_id}",
            daemon=True,
        )
        process.start()
        result = None
        failure = None
        while result is None and failure is None:
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"COG conversion exceeded bounded deadline ({max_runtime_seconds:g}s)."
                )
            try:
                event = messages.get(timeout=min(0.25, max(0.01, deadline - time.monotonic())))
            except queue.Empty:
                if process.is_alive():
                    continue
                try:
                    event = messages.get(timeout=1)
                except queue.Empty:
                    break
            event_type = event.get("type")
            if event_type == "metadata":
                meta = event.get("metadata") or {}
                _update(
                    cog_task_id,
                    message=(
                        f"源：{meta.get('source_width')}x{meta.get('source_height')} "
                        f"{meta.get('source_crs')}"
                    ),
                )
            elif event_type == "progress":
                _update(
                    cog_task_id,
                    progress=min(int(event.get("progress") or 0), 99),
                    message=str(event.get("message") or "转换中"),
                )
            elif event_type == "success":
                result = event.get("result")
            elif event_type == "failure":
                failure = event

        process.join(timeout=5)
        if failure is not None:
            raise CogWorkerError(
                str(failure.get("error_class") or "COG_CONVERSION_FAILED"),
                f"{failure.get('error_type') or 'COGError'}: "
                f"{failure.get('error') or 'COG conversion failed'}",
            )
        if not isinstance(result, dict):
            raise CogWorkerError(
                "COG_WORKER_CRASHED",
                f"COG worker exited without a result (exit_code={process.exitcode})."
            )
        _update(
            cog_task_id, status="success", progress=100, message="转换完成",
            result=result, error=None, error_class=None,
        )
        succeeded = True
        logger.info("COG 转换完成 task=%s size=%sx%s crs=%s", cog_task_id, result["width"], result["height"], result["crs"])
    except Exception as exc:  # noqa: BLE001
        logger.exception("COG 转换失败 task=%s", cog_task_id)
        _update(
            cog_task_id,
            status="failed",
            message="转换失败",
            error=str(exc),
            error_class=_classify_exception(exc),
        )
    finally:
        if process is not None and process.is_alive():
            process.terminate()
            process.join(timeout=5)
            if process.is_alive():
                process.kill()
                process.join(timeout=5)
        if not succeeded:
            _remove_partial_output(output_path)
        if messages is not None:
            messages.cancel_join_thread()
            messages.close()
        with _OUTPUT_LOCKS_LOCK:
            if _ACTIVE_OUTPUTS.get(output_path) == cog_task_id:
                _ACTIVE_OUTPUTS.pop(output_path, None)


def convert_cog(*, input_path: str, output_path: str) -> dict[str, Any]:
    """提交 COG 转换，返回 cog_task_id。

    - 源已是合格预览 COG：同步标记 success，cog_path=源路径，不写 output、不占额外磁盘。
    - 否则：异步转 EPSG:4326 COG；同一 output_path 进行中则幂等返回既有任务。
    """
    if not input_path or not os.path.isfile(input_path):
        raise ValueError("input_path 不存在：" + str(input_path))
    if not output_path:
        raise ValueError("output_path 不能为空")
    input_path = os.path.realpath(input_path)
    output_path = os.path.realpath(output_path)
    if os.path.normcase(input_path) == os.path.normcase(output_path):
        raise ValueError("output_path 不得覆盖 input_path")

    lock = _output_lock(output_path)
    with lock:
        with _OUTPUT_LOCKS_LOCK:
            active = _ACTIVE_OUTPUTS.get(output_path)
        if active and active in _TASKS and _TASKS[active]["status"] in ("pending", "running"):
            return {"cog_task_id": active, "reused": False}

        if is_qualified_preview_cog(input_path):
            cog_task_id = _new_task()
            _mark_reuse_success(cog_task_id, input_path)
            return {"cog_task_id": cog_task_id, "reused": True}

        cog_task_id = _new_task()
        with _OUTPUT_LOCKS_LOCK:
            _ACTIVE_OUTPUTS[output_path] = cog_task_id
    threading.Thread(target=_run, args=(cog_task_id, input_path, output_path), daemon=True).start()
    return {"cog_task_id": cog_task_id, "reused": False}


def get_status(cog_task_id: str) -> dict[str, Any]:
    with _TASKS_LOCK:
        task = _TASKS.get(cog_task_id)
        if task is None:
            raise LookupError(f"COG 任务不存在：{cog_task_id}")
        return dict(task)
