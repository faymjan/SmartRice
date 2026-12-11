#!/usr/bin/env python3
"""为 smart-rice-images 桶配置 MinIO/S3 CORS（浏览器分片直传需暴露 ETag）。

用法:
  python CODE/server/scripts/minio_configure_cors.py
  python CODE/server/scripts/minio_configure_cors.py --verify-only
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

DEFAULT_ENDPOINT = os.getenv("SMART_RICE_MINIO_ENDPOINT", "http://127.0.0.1:19000")
DEFAULT_ACCESS_KEY = os.getenv("SMART_RICE_MINIO_ACCESS_KEY", "")
DEFAULT_SECRET_KEY = os.getenv("SMART_RICE_MINIO_SECRET_KEY", "")
DEFAULT_BUCKET = "smart-rice-images"

CORS_RULE = {
    "CORSRules": [
        {
            "AllowedHeaders": ["*"],
            "AllowedMethods": ["GET", "PUT", "HEAD", "POST", "DELETE"],
            "AllowedOrigins": [
                "http://127.0.0.1:5173",
                "http://localhost:5173",
                "http://127.0.0.1:12653",
                "http://localhost:12653",
                "*",
            ],
            "ExposeHeaders": ["ETag", "x-amz-request-id", "x-amz-id-2"],
            "MaxAgeSeconds": 3600,
        }
    ]
}


def _client(endpoint: str, access_key: str, secret_key: str):
    try:
        import boto3
        from botocore.client import Config
    except ImportError as exc:
        raise SystemExit("请先安装 boto3: pip install boto3") from exc

    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name="us-east-1",
        config=Config(signature_version="s3v4"),
    )


def get_cors(client, bucket: str) -> dict | None:
    try:
        return client.get_bucket_cors(Bucket=bucket)
    except client.exceptions.ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in {"NoSuchCORSConfiguration", "NoSuchBucket"}:
            return None
        raise


def cors_has_etag_exposed(cors: dict | None) -> bool:
    if not cors:
        return False
    for rule in cors.get("CORSRules", []):
        exposed = [str(h).lower() for h in rule.get("ExposeHeaders", [])]
        if "etag" in exposed:
            return True
    return False


def apply_cors(client, bucket: str) -> None:
    script_dir = Path(__file__).resolve().parent
    mc_path = script_dir / "mc.exe"
    cors_json = script_dir / "minio-cors-smart-rice-images.json"
    if mc_path.is_file() and cors_json.is_file():
        alias = "smart-rice-minio"
        endpoint = client.meta.endpoint_url.replace("https://", "").replace("http://", "")
        access_key = client._request_signer._credentials.access_key  # noqa: SLF001
        secret_key = client._request_signer._credentials.secret_key  # noqa: SLF001
        import subprocess

        subprocess.run([str(mc_path), "alias", "set", alias, f"http://{endpoint}", access_key, secret_key], check=True)
        subprocess.run([str(mc_path), "cors", "set", f"{alias}/{bucket}", str(cors_json)], check=True)
        print(f"已通过 mc 写入 CORS: bucket={bucket}")
        return

    client.put_bucket_cors(Bucket=bucket, CORSConfiguration=CORS_RULE)
    print(f"已写入 CORS 配置: bucket={bucket}")


def apply_cors_with_mc(endpoint: str, access_key: str, secret_key: str, bucket: str) -> bool:
    script_dir = Path(__file__).resolve().parent
    mc_path = script_dir / "mc.exe"
    cors_json = script_dir / "minio-cors-smart-rice-images.json"
    if not mc_path.is_file() or not cors_json.is_file():
        return False
    import subprocess

    alias = "smart-rice-minio"
    host = endpoint.rstrip("/")
    subprocess.run([str(mc_path), "alias", "set", alias, host, access_key, secret_key], check=True)
    subprocess.run([str(mc_path), "cors", "set", f"{alias}/{bucket}", str(cors_json)], check=True)
    print(f"已通过 mc 写入 CORS: bucket={bucket}")
    return True


def verify_cors(client, bucket: str) -> bool:
    cors = get_cors(client, bucket)
    print("当前 CORS 配置:")
    print(json.dumps(cors or {}, ensure_ascii=False, indent=2))
    ok = cors_has_etag_exposed(cors)
    print("ExposeHeaders 含 ETag:", "是" if ok else "否")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description="配置 MinIO bucket CORS")
    parser.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    parser.add_argument("--access-key", default=DEFAULT_ACCESS_KEY)
    parser.add_argument("--secret-key", default=DEFAULT_SECRET_KEY)
    parser.add_argument("--bucket", default=DEFAULT_BUCKET)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    if not args.access_key or not args.secret_key:
        parser.error("MinIO credentials are required via SMART_RICE_MINIO_ACCESS_KEY/SMART_RICE_MINIO_SECRET_KEY or CLI arguments")

    client = _client(args.endpoint, args.access_key, args.secret_key)

    if args.verify_only:
        return 0 if verify_cors(client, args.bucket) else 1

    try:
        apply_cors(client, args.bucket)
    except Exception as exc:
        print(f"boto3 PutBucketCors 失败: {exc}")
        if apply_cors_with_mc(args.endpoint, args.access_key, args.secret_key, args.bucket):
            pass
        else:
            print(
                "请下载 mc.exe 到 scripts/ 目录后重试，或在 MinIO Console 手动配置 CORS（ExposeHeaders 含 ETag）",
                file=sys.stderr,
            )
            return 1
    return 0 if verify_cors(client, args.bucket) else 1


if __name__ == "__main__":
    raise SystemExit(main())
