"""卫星任务打包下载编排。"""
from __future__ import annotations

import os
from typing import Any, Callable


class PackNotFound(Exception):
    def __init__(self, message: str = "没有可打包的文件"):
        super().__init__(message)
        self.message = message


class PackParamInvalid(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def resolve_output_file(rel_path: str, *, output_base_str: str) -> str:
    """将输出目录相对路径解析为安全绝对路径；非法则抛 PackParamInvalid / PackNotFound。"""
    if not rel_path:
        raise PackNotFound("请求路径为空")
    if any(x in rel_path for x in (":", "\\")):
        raise PackParamInvalid("请求路径非法")
    base = os.path.realpath(output_base_str)
    target = os.path.realpath(os.path.join(base, rel_path))
    if not target.startswith(base + os.sep) and target != base:
        raise PackParamInvalid("请求路径越界")
    if not os.path.isfile(target):
        raise PackNotFound("文件不存在")
    return target


def resolve_task_download_zip(
    task_id: str,
    *,
    get_task_download_path: Callable[[str], str | None] | None = None,
) -> str:
    """解析扫码下载农机 ZIP 绝对路径。"""
    if get_task_download_path is None:
        get_task_download_path = lookup_task_download_path
    safe_task_id = str(task_id or "").strip()
    if not safe_task_id or any(x in safe_task_id for x in ("..", "/", "\\", ":")):
        raise PackParamInvalid("task_id 非法")
    zip_path = get_task_download_path(safe_task_id)
    if not zip_path:
        raise PackNotFound("文件不存在或已过期")
    zip_abs = os.path.realpath(os.path.abspath(zip_path))
    if not os.path.isfile(zip_abs):
        raise PackNotFound("文件不存在或已过期")
    return zip_abs


def lookup_task_download_path(task_id: str) -> str | None:
    """门面：任务扫码 ZIP 注册表查询。"""

    return get_task_download_path(task_id)


def resolve_overlay_pack_rels_from_metadata(*args: Any, **kwargs: Any) -> list[str]:
    from service.satellite_payload_helpers import (
        resolve_overlay_pack_rels_from_metadata as _impl,
    )

    return _impl(*args, **kwargs)


def resolve_manifest_rel_from_metadata(*args: Any, **kwargs: Any) -> str | None:
    from service.satellite_payload_helpers import (
        resolve_manifest_rel_from_metadata as _impl,
    )

    return _impl(*args, **kwargs)


def resolve_group_pack_rels(*args: Any, **kwargs: Any) -> tuple[str, list[str]]:
    from service.satellite_payload_helpers import (
        resolve_group_pack_rels as _impl,
    )

    return _impl(*args, **kwargs)

def _zip_utils():
    from utils.file_utils import build_zip_from_files, force_group_sidecars

    return build_zip_from_files, force_group_sidecars


def build_pack_info(
    task_basename: str,
    *,
    output_base_str: str,
    ensure_task_output_dir: Callable[[str], Any],
    download_url: Callable[[str], str],
) -> dict[str, Any]:
    ensure_task_output_dir(task_basename)
    bundles = {
        "project_all": {"zip_rel": f"{task_basename}/project_all.zip"},
        "rasters_all": {"zip_rel": f"{task_basename}/rasters_all.zip"},
        "meta_bundle": {"zip_rel": f"{task_basename}/meta_bundle.zip"},
        "prescription_bundle": {"zip_rel": f"{task_basename}/prescription_bundle.zip"},
        "prescription_machine": {"zip_rel": f"{task_basename}/prescription_machine.zip"},
    }
    base = os.path.realpath(output_base_str)
    for key, item in bundles.items():
        rel = item["zip_rel"]
        abs_p = os.path.realpath(os.path.join(output_base_str, rel))
        if not abs_p.startswith(base + os.sep):
            raise PackParamInvalid("非法路径")
        if os.path.isfile(abs_p):
            item["zip_url"] = download_url(rel)
            continue
        if key == "project_all":
            item["zip_url"] = f"/api/download-zip/{task_basename}"
        elif key == "rasters_all":
            item["zip_url"] = f"/api/download-hd-zip/{task_basename}"
        elif key == "prescription_machine":
            item["zip_url"] = f"/api/download-pack/prescription_machine/{task_basename}"
        else:
            item["zip_url"] = ""
    return {"bundles": bundles}


def build_overlay_pack_zip(
    task_basename: str,
    *,
    ensure_task_output_dir: Callable[[str], Any],
    resolve_overlay_pack_rels_from_metadata: Callable[..., list[str]],
    logger: Any,
) -> tuple[str, str]:
    out_dir = str(ensure_task_output_dir(task_basename))
    build_zip_from_files, force_group_sidecars = _zip_utils()
    force_group_sidecars(out_dir)
    rels = resolve_overlay_pack_rels_from_metadata(out_dir, logger=logger)
    if not rels:
        raise PackNotFound()
    zip_name = "prescription_with_overlay.zip"
    zip_abs = os.path.join(out_dir, zip_name)
    build_zip_from_files(out_dir, rels, zip_abs)
    return zip_abs, zip_name


def build_group_pack_zip(
    group: str,
    task_basename: str,
    *,
    ensure_task_output_dir: Callable[[str], Any],
    resolve_manifest_rel_from_metadata: Callable[..., str | None],
    resolve_group_pack_rels: Callable[..., tuple[str, list[str]]],
    logger: Any,
) -> tuple[str, str]:
    out_dir = str(ensure_task_output_dir(task_basename))
    build_zip_from_files, force_group_sidecars = _zip_utils()
    force_group_sidecars(out_dir)
    manifest_rel = resolve_manifest_rel_from_metadata(
        out_dir,
        ["crop_fertilizer_prescription_tif", "rice_fertilizer_prescription_tif"],
        logger=logger,
    )
    try:
        group, rels = resolve_group_pack_rels(out_dir, group, manifest_rel=manifest_rel)
    except ValueError as exc:
        raise PackParamInvalid("未知的打包分组") from exc
    if not rels:
        raise PackNotFound()
    zip_name = f"{group}.zip"
    zip_abs = os.path.join(out_dir, zip_name)
    build_zip_from_files(out_dir, rels, zip_abs)
    return zip_abs, zip_name


def ensure_project_all_zip(
    task_basename: str,
    *,
    ensure_task_output_dir: Callable[[str], Any],
) -> tuple[str, str]:
    out_dir = str(ensure_task_output_dir(task_basename))
    build_zip_from_files, force_group_sidecars = _zip_utils()
    force_group_sidecars(out_dir)
    zip_name = "project_all.zip"
    zip_abs = os.path.join(out_dir, zip_name)
    if not os.path.isfile(zip_abs):
        rels: list[str] = []
        for root, _, files in os.walk(out_dir):
            for fn in files:
                if fn.lower().endswith(".zip"):
                    continue
                abs_p = os.path.join(root, fn)
                if not os.path.isfile(abs_p):
                    continue
                rels.append(os.path.relpath(abs_p, out_dir).replace("\\", "/"))
        if not rels:
            raise PackNotFound()
        build_zip_from_files(out_dir, rels, zip_abs)
    return zip_abs, zip_name


def ensure_rasters_all_zip(
    task_basename: str,
    *,
    ensure_task_output_dir: Callable[[str], Any],
) -> tuple[str, str]:
    out_dir = str(ensure_task_output_dir(task_basename))
    build_zip_from_files, force_group_sidecars = _zip_utils()
    force_group_sidecars(out_dir)
    zip_name = "rasters_all.zip"
    zip_abs = os.path.join(out_dir, zip_name)
    if not os.path.isfile(zip_abs):
        rels: list[str] = []
        exts = (".tif", ".tiff", ".tfw", ".prj", ".ovr", ".aux.xml", ".png", ".pdf", ".json", ".xml")
        for root, _, files in os.walk(out_dir):
            for fn in files:
                if not fn.lower().endswith(exts):
                    continue
                abs_p = os.path.join(root, fn)
                if not os.path.isfile(abs_p):
                    continue
                rels.append(os.path.relpath(abs_p, out_dir).replace("\\", "/"))
        if not rels:
            raise PackNotFound("没有可打包的高清文件")
        build_zip_from_files(out_dir, rels, zip_abs)
    return zip_abs, zip_name


import base64
import os
import uuid
from io import BytesIO

try:
    import qrcode
except Exception:  # pragma: no cover
    qrcode = None  # type: ignore

_qr_download_registry: dict[str, str] = {}


def register_task_download(zip_path: str) -> str:
    task_id = f'task_{uuid.uuid4().hex[:12]}'
    _qr_download_registry[task_id] = os.path.realpath(os.path.abspath(zip_path))
    return task_id


def get_task_download_path(task_id: str) -> str | None:
    return _qr_download_registry.get(str(task_id or '').strip())


def generate_qr_base64(url: str) -> str:
    if qrcode is None:
        raise RuntimeError('QR_DEPENDENCY_MISSING|缺少 qrcode 依赖，请先安装 requirements.txt。')
    qr = qrcode.QRCode(version=1, box_size=8, border=2)
    qr.add_data(str(url or '').strip())
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')
    buffered = BytesIO()
    img.save(buffered, format='PNG')
    return base64.b64encode(buffered.getvalue()).decode('utf-8')
