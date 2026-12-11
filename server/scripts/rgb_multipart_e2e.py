#!/usr/bin/env python3
"""RGB 处方 MinIO 分片直传 + generate 全链路 E2E（不经浏览器）。

用法:
  python CODE/server/scripts/rgb_multipart_e2e.py \\
    --tif "D:/.../20230802 RGB_transparent_mosaic_group1.tif" \\
    --spring-base http://127.0.0.1:12653 \\
    --skip-generate

依赖: pip install httpx boto3 cryptography
"""
from __future__ import annotations

import argparse
import base64
import getpass
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import httpx

RSA_PUBLIC_KEY_PEM = os.environ.get("SMART_RICE_RSA_PUBLIC_KEY", "").replace("\\n", "\n").strip()
if not RSA_PUBLIC_KEY_PEM.startswith("-----BEGIN PUBLIC KEY-----"):
    raise RuntimeError("SMART_RICE_RSA_PUBLIC_KEY is missing or malformed")

PART_SIZE = 16 * 1024 * 1024
PART_URL_BATCH = 10
UPLOAD_CONCURRENCY = 4


def encrypt_password(plain: str) -> str:
    from cryptography.hazmat.backends import default_backend
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    public_key = serialization.load_pem_public_key(
        RSA_PUBLIC_KEY_PEM.encode("utf-8"), backend=default_backend()
    )
    encrypted = public_key.encrypt(plain.encode("utf-8"), padding.PKCS1v15())
    return base64.b64encode(encrypted).decode("ascii")


class SpringClient:
    def __init__(self, base_url: str, account: str, password: str):
        self.base = base_url.rstrip("/")
        # generate 会同步等待提交算法（含 MinIO 下载），读超时需与 Spring read-timeout-ms 对齐
        self.client = httpx.Client(
            base_url=self.base,
            timeout=httpx.Timeout(connect=30.0, read=600.0, write=600.0, pool=30.0),
        )
        token = self._login(account, password)
        self.client.headers["Authorization"] = f"Bearer {token}"

    def _login(self, account: str, password: str) -> str:
        resp = self.client.post(
            "/auth/login",
            json={"userAccount": account, "encryptedPassword": encrypt_password(password)},
        )
        resp.raise_for_status()
        body = resp.json()
        if body.get("code") != 200:
            raise RuntimeError(f"登录失败: {body}")
        data = body.get("data") or {}
        token = data.get("tokenValue") or data.get("token")
        if not token:
            raise RuntimeError(f"登录响应无 token: {body}")
        print(f"登录成功: {account}")
        return str(token)

    def api_json(self, method: str, path: str, **kwargs) -> dict:
        resp = self.client.request(method, path, **kwargs)
        resp.raise_for_status()
        body = resp.json()
        if body.get("code") not in (200, None):
            raise RuntimeError(f"{method} {path} 失败: {body}")
        return body

    def create_rgb_task(self, name: str) -> str:
        body = self.api_json(
            "POST",
            "/business/prescription-task",
            json={
                "taskName": name,
                "taskDesc": "RGB multipart E2E",
                "algorithmMode": "rgb",
                "inputParams": {
                    "fertilizerType": "urea",
                    "nitrogenPercent": 46,
                    "ns": 100,
                    "dat": 30,
                    "rProduct": 15,
                    "cropType": "rice",
                    "levels": 5,
                    "classificationMode": "quantile",
                    "vegIndexMode": "auto",
                    "bandOrder": "AUTO",
                },
                "autoExecute": False,
            },
        )
        task_id = str(body["data"])
        print(f"创建任务 taskId={task_id}")
        return task_id

    def init_multipart(self, task_id: str, file_path: Path) -> dict:
        size = file_path.stat().st_size
        body = self.api_json(
            "POST",
            f"/business/prescription-task/{task_id}/upload/multipart/init",
            json={
                "originalName": file_path.name,
                "fileSize": size,
                "contentType": "image/tiff",
                "partSize": PART_SIZE,
            },
        )
        data = body["data"]
        print(
            f"init uploadSessionId={data['uploadSessionId']} partCount={data['partCount']} "
            f"objectKey={data['objectKey']}"
        )
        return data

    def presign_parts(self, task_id: str, upload_session_id: str, part_numbers: list[int]) -> list[dict]:
        body = self.api_json(
            "POST",
            f"/business/prescription-task/{task_id}/upload/multipart/part-urls",
            json={"uploadSessionId": str(upload_session_id), "partNumbers": part_numbers},
        )
        return body["data"]["parts"]

    def complete_multipart(self, task_id: str, upload_session_id: str, parts: list[dict]) -> dict:
        body = self.api_json(
            "POST",
            f"/business/prescription-task/{task_id}/upload/multipart/complete",
            json={
                "uploadSessionId": str(upload_session_id),
                "parts": [{"partNumber": p["partNumber"], "etag": p["etag"]} for p in parts],
            },
            timeout=120.0,
        )
        data = body["data"]
        print(f"complete objectKey={data.get('objectKey')} fileSize={data.get('fileSize')}")
        return data

    def get_status(self, task_id: str, upload_session_id: str | None = None) -> dict:
        params = {"uploadSessionId": upload_session_id} if upload_session_id else None
        body = self.api_json(
            "GET",
            f"/business/prescription-task/{task_id}/upload/multipart/status",
            params=params,
        )
        return body["data"]

    def generate(self, task_id: str) -> dict:
        body = self.api_json("POST", f"/business/prescription-task/{task_id}/generate", timeout=600.0)
        return body["data"]

    def get_task(self, task_id: str) -> dict:
        body = self.api_json("GET", f"/business/prescription-task/{task_id}")
        return body["data"]


def read_part_bytes(file_path: Path, part_number: int, part_size: int) -> bytes:
    start = (part_number - 1) * part_size
    with file_path.open("rb") as fh:
        fh.seek(start)
        return fh.read(part_size)


def upload_part(url: str, chunk: bytes, part_number: int) -> tuple[int, str]:
    with httpx.Client(timeout=httpx.Timeout(600.0, connect=30.0)) as client:
        resp = client.put(url, content=chunk)
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"分片 {part_number} PUT 失败 HTTP {resp.status_code}: {resp.text[:200]}")
        etag = resp.headers.get("ETag") or resp.headers.get("etag")
        if not etag:
            raise RuntimeError(
                f"分片 {part_number} 未返回 ETag，请检查 MinIO CORS ExposeHeaders"
            )
        return part_number, etag


def upload_all_parts(
    spring: SpringClient,
    task_id: str,
    upload_session_id: str,
    part_count: int,
    file_path: Path,
) -> list[dict]:
    completed: dict[int, str] = {}
    pending = list(range(1, part_count + 1))
    started = time.time()
    uploaded_bytes = 0
    file_size = file_path.stat().st_size

    while pending:
        batch_nums = pending[:PART_URL_BATCH]
        pending = pending[PART_URL_BATCH:]
        signed = spring.presign_parts(task_id, upload_session_id, batch_nums)

        with ThreadPoolExecutor(max_workers=UPLOAD_CONCURRENCY) as pool:
            futures = {}
            for item in signed:
                pn = int(item["partNumber"])
                chunk = read_part_bytes(file_path, pn, PART_SIZE)
                futures[pool.submit(upload_part, item["url"], chunk, pn)] = pn

            for future in as_completed(futures):
                pn, etag = future.result()
                completed[pn] = etag
                uploaded_bytes += min(PART_SIZE, file_size - (pn - 1) * PART_SIZE)
                pct = min(99, int(uploaded_bytes * 100 / file_size))
                elapsed = time.time() - started
                speed = uploaded_bytes / max(elapsed, 1) / (1024 * 1024)
                print(
                    f"  分片 {len(completed)}/{part_count} ({pct}%) "
                    f"{uploaded_bytes / (1024 * 1024):.1f}MB "
                    f"speed={speed:.1f}MB/s"
                )

    return [{"partNumber": pn, "etag": completed[pn]} for pn in sorted(completed)]


def poll_task(spring: SpringClient, task_id: str, timeout_sec: int) -> dict:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        task = spring.get_task(task_id)
        status = task.get("status")
        progress = task.get("progress")
        msg = task.get("progressMessage") or ""
        print(f"  task status={status} progress={progress}% {msg}")
        if status in {"success", "failed"}:
            return task
        time.sleep(3)
    raise TimeoutError(f"任务 {task_id} 在 {timeout_sec}s 内未结束")


def verify_cors_etag() -> bool:
    try:
        import subprocess

        result = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).with_name("minio_configure_cors.py")),
                "--verify-only",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        print(result.stdout)
        return result.returncode == 0
    except Exception as exc:
        print(f"CORS 验证跳过: {exc}")
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description="RGB multipart E2E")
    parser.add_argument("--tif", help="RGB 输入 TIFF 路径")
    parser.add_argument("--spring-base", default="http://127.0.0.1:12653")
    parser.add_argument("--account", default="superAdmin")
    parser.add_argument("--skip-generate", action="store_true", help="仅测上传+complete")
    parser.add_argument("--generate-only", help="跳过上传，对已有 taskId 仅执行 generate+轮询")
    parser.add_argument("--generate-timeout", type=int, default=1800)
    parser.add_argument("--skip-cors-check", action="store_true")
    args = parser.parse_args()

    if not args.generate_only and not args.tif:
        print("请提供 --tif 或 --generate-only", file=sys.stderr)
        return 1

    file_path = Path(args.tif) if args.tif else None
    if file_path and not file_path.is_file():
        print(f"文件不存在: {file_path}", file=sys.stderr)
        return 1

    if file_path:
        size_mb = file_path.stat().st_size / (1024 * 1024)
        part_count = math.ceil(file_path.stat().st_size / PART_SIZE)
        print(f"目标文件: {file_path.name} ({size_mb:.1f} MB, {part_count} 分片)")

    if not args.skip_cors_check:
        print("\n=== 检查 MinIO CORS ===")
        if not verify_cors_etag():
            print("CORS 未正确配置 ETag，请先运行 minio_configure_cors.py", file=sys.stderr)
            return 1

    spring = SpringClient(args.spring_base, args.account, getpass.getpass("Local account password: "))

    if args.generate_only:
        task_id = str(args.generate_only)
        print(f"续跑 generate taskId={task_id}")
    else:
        task_id = spring.create_rgb_task(f"E2E-RGB-{int(time.time())}")

        print("\n=== init multipart ===")
        init_data = spring.init_multipart(task_id, file_path)
        upload_session_id = str(init_data["uploadSessionId"])
        part_count = int(init_data["partCount"])

        print("\n=== 上传分片至 MinIO ===")
        t0 = time.time()
        parts = upload_all_parts(spring, task_id, upload_session_id, part_count, file_path)
        print(f"上传完成，耗时 {time.time() - t0:.1f}s")

        print("\n=== status（上传后） ===")
        status = spring.get_status(task_id, upload_session_id)
        print(
            f"status={status.get('status')} uploaded={len(status.get('uploadedPartNumbers') or [])}/"
            f"{status.get('partCount')}"
        )

        print("\n=== complete ===")
        spring.complete_multipart(task_id, upload_session_id, parts)

        task = spring.get_task(task_id)
        print(f"任务详情 status={task.get('status')}")

        if args.skip_generate:
            print("\nE2E 上传链路 OK（已跳过 generate）")
            return 0

    print("\n=== generate ===")
    try:
        rgb_health = httpx.get("http://127.0.0.1:18880/rgb/api/health", timeout=5.0)
        print(f"RGB Python health: {rgb_health.status_code}")
    except Exception as exc:
        print(f"警告: RGB Python 未启动 ({exc})，generate 可能失败")

    spring.generate(task_id)

    print("\n=== 轮询任务进度 ===")
    final = poll_task(spring, task_id, args.generate_timeout)
    if final.get("status") != "success":
        print(f"generate 失败: {final}", file=sys.stderr)
        return 1

    print("\n=== E2E 全链路成功 ===")
    print(f"taskId={task_id} status=success")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
