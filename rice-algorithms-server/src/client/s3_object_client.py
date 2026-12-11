"""S3 / MinIO / RustFS 对象读写客户端（供 RGB 等从 object_key 拉输入影像）。"""
from __future__ import annotations

import os
from typing import Any

from common.logging_utils import get_logger
from config.application_config import get_application_config
from config.application_settings import RustFsSettings

logger = get_logger("s3_object_client")


def resolve_rust_fs_settings() -> RustFsSettings:
    """优先 application.yml spring.rust-fs；OS 环境变量已在 loader 中覆盖。"""
    return get_application_config().spring.rust_fs


def build_s3_client(settings: RustFsSettings | None = None) -> Any:
    try:
        import boto3
        from botocore.config import Config as BotoConfig
    except Exception as exc:  # pragma: no cover
        raise RuntimeError("S3 客户端需要 boto3，请先安装依赖。") from exc

    cfg = settings or resolve_rust_fs_settings()
    endpoint = (cfg.endpoint or "").strip()
    if not endpoint:
        raise RuntimeError("未配置对象存储 endpoint（spring.rust-fs.endpoint / RGB_S3_ENDPOINT）。")

    access_key = (cfg.access_key or "").strip()
    secret_key = (cfg.secret_key or "").strip()
    if not access_key or not secret_key:
        raise RuntimeError("未配置对象存储 access-key / secret-key。")

    kwargs: dict[str, Any] = {
        "endpoint_url": endpoint,
        "aws_access_key_id": access_key,
        "aws_secret_access_key": secret_key,
        "region_name": (cfg.region or "us-east-1").strip() or "us-east-1",
        "config": BotoConfig(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
        ),
    }
    return boto3.client("s3", **kwargs)


def download_object_to_file(
    *,
    object_key: str,
    dest_path: str,
    bucket: str | None = None,
    settings: RustFsSettings | None = None,
) -> str:
    """流式下载对象到本地文件；返回实际使用的 bucket。"""
    cfg = settings or resolve_rust_fs_settings()
    key = str(object_key or "").strip().lstrip("/")
    if not key:
        raise ValueError("object_key 为空")

    resolved_bucket = str(bucket or "").strip() or (cfg.bucket_name or "").strip()
    if not resolved_bucket:
        raise RuntimeError("未配置对象存储 bucket（image_bucket / spring.rust-fs.bucket-name）。")

    client = build_s3_client(cfg)
    os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
    logger.info(
        "S3 download start bucket=%s key=%s dest=%s",
        resolved_bucket,
        key,
        dest_path,
    )
    client.download_file(resolved_bucket, key, dest_path)
    size = os.path.getsize(dest_path) if os.path.isfile(dest_path) else 0
    logger.info(
        "S3 download done bucket=%s key=%s bytes=%s",
        resolved_bucket,
        key,
        size,
    )
    return resolved_bucket


def upload_file(
    *,
    local_path: str,
    object_key: str,
    bucket: str | None = None,
    content_type: str | None = None,
    settings: RustFsSettings | None = None,
) -> dict[str, Any]:
    """上传本地文件到对象存储；返回 bucket/key/etag/size_bytes。"""
    cfg = settings or resolve_rust_fs_settings()
    key = str(object_key or "").strip().lstrip("/")
    if not key:
        raise ValueError("object_key 为空")
    if not local_path or not os.path.isfile(local_path):
        raise FileNotFoundError(f"本地文件不存在: {local_path}")

    resolved_bucket = str(bucket or "").strip() or (cfg.bucket_name or "").strip()
    if not resolved_bucket:
        raise RuntimeError("未配置对象存储 bucket（spring.rust-fs.bucket-name）。")

    size = os.path.getsize(local_path)
    extra: dict[str, Any] = {}
    if content_type:
        extra["ContentType"] = content_type

    client = build_s3_client(cfg)
    logger.info(
        "S3 upload start bucket=%s key=%s src=%s bytes=%s",
        resolved_bucket,
        key,
        local_path,
        size,
    )
    with open(local_path, "rb") as fh:
        if extra:
            client.upload_fileobj(fh, resolved_bucket, key, ExtraArgs=extra)
        else:
            client.upload_fileobj(fh, resolved_bucket, key)
    head = client.head_object(Bucket=resolved_bucket, Key=key)
    etag = str(head.get("ETag") or "").strip().strip('"')
    logger.info(
        "S3 upload done bucket=%s key=%s etag=%s bytes=%s",
        resolved_bucket,
        key,
        etag,
        size,
    )
    return {
        "bucket": resolved_bucket,
        "object_key": key,
        "etag": etag,
        "size_bytes": size,
        "content_type": content_type or head.get("ContentType"),
    }


def delete_object(
    *,
    object_key: str,
    bucket: str | None = None,
    settings: RustFsSettings | None = None,
) -> None:
    """删除对象（best-effort 调用方可吞异常）。"""
    cfg = settings or resolve_rust_fs_settings()
    key = str(object_key or "").strip().lstrip("/")
    if not key:
        return
    resolved_bucket = str(bucket or "").strip() or (cfg.bucket_name or "").strip()
    if not resolved_bucket:
        return
    client = build_s3_client(cfg)
    client.delete_object(Bucket=resolved_bucket, Key=key)
    logger.info("S3 delete done bucket=%s key=%s", resolved_bucket, key)
