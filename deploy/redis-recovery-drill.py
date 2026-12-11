#!/usr/bin/env python3
"""Run an isolated Redis AOF crash/restart and namespace recovery drill."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def port_is_listening(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.settimeout(0.25)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def require_isolated_port(port: int) -> None:
    if not 1024 <= port <= 65535 or port in (6379, 12653, 16539, 18088):
        raise ValueError("Redis drill requires a non-production high port")
    if port_is_listening(port):
        raise RuntimeError(f"Redis drill port {port} is already occupied; nothing was stopped")


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def start_server(executable: Path, port: int, data_dir: Path, log_path: Path) -> tuple[subprocess.Popen[bytes], object]:
    try:
        import redis
    except ImportError as exc:
        raise RuntimeError("redis-py is required for the recovery drill") from exc
    log = log_path.open("ab")
    command = [
        str(executable),
        "--port", str(port),
        "--bind", "127.0.0.1",
        "--protected-mode", "yes",
        "--dir", str(data_dir),
        "--appendonly", "yes",
        "--appendfsync", "everysec",
        "--save", "",
        "--maxmemory", "64mb",
        "--maxmemory-policy", "noeviction",
    ]
    process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, cwd=data_dir)
    process._smart_rice_log = log  # type: ignore[attr-defined]
    client = redis.Redis(host="127.0.0.1", port=port, db=10, decode_responses=True,
                         socket_connect_timeout=1, socket_timeout=2, protocol=2)
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Isolated Redis exited with code {process.returncode}")
        try:
            if client.ping():
                return process, client
        except redis.RedisError:
            pass
        time.sleep(0.1)
    raise RuntimeError("Isolated Redis readiness timed out after 20s")


def stop_server(process: subprocess.Popen[bytes], *, crash: bool) -> None:
    if process.poll() is None:
        if crash:
            process.kill()
        else:
            process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
    log = getattr(process, "_smart_rice_log", None)
    if log:
        log.close()


def run(args: argparse.Namespace) -> dict[str, object]:
    require_isolated_port(args.port)
    executable = args.redis_server.resolve()
    if not executable.is_file():
        raise FileNotFoundError(f"Redis server executable missing: {executable}")
    evidence = args.evidence_dir.resolve()
    if evidence.exists() and any(evidence.iterdir()):
        raise ValueError(f"Evidence directory must be absent or empty: {evidence}")
    data = evidence / "data"
    data.mkdir(parents=True, exist_ok=True)
    log = evidence / "redis.log"
    started = time.monotonic()
    first = second = None
    try:
        first, db10 = start_server(executable, args.port, data, log)
        import redis
        db11 = redis.Redis(host="127.0.0.1", port=args.port, db=11, decode_responses=True,
                           socket_connect_timeout=1, socket_timeout=2, protocol=2)
        values = {
            "rgb:progress:recovery-drill": '{"status":"RUNNING"}',
            "uav:progress:recovery-drill": '{"status":"FAILED"}',
            "satellite:progress:recovery-drill": "{malformed-json",
        }
        for key, value in values.items():
            db10.set(key, value, ex=300)
        db11.set("qa:auth:recovery-drill", "isolated", ex=300)
        if db10.get("qa:auth:recovery-drill") is not None or db11.get("rgb:progress:recovery-drill") is not None:
            raise RuntimeError("Redis DB namespace isolation failed before restart")
        # everysec is the production durability policy. Wait one complete fsync
        # interval before the deliberate abrupt process kill.
        time.sleep(1.25)
        stop_server(first, crash=True)
        first = None
        deadline = time.monotonic() + 10
        while port_is_listening(args.port) and time.monotonic() < deadline:
            time.sleep(0.05)
        if port_is_listening(args.port):
            raise RuntimeError("Crashed isolated Redis left a listener")
        down_classified = False
        try:
            db10.ping()
        except (redis.ConnectionError, redis.TimeoutError):
            down_classified = True
        if not down_classified:
            raise RuntimeError("Redis service-down state was not classified as a connection failure")
        second, recovered10 = start_server(executable, args.port, data, log)
        recovered11 = redis.Redis(host="127.0.0.1", port=args.port, db=11, decode_responses=True,
                                  socket_connect_timeout=1, socket_timeout=2, protocol=2)
        recovered = {key: recovered10.get(key) for key in values}
        if recovered != values or recovered11.get("qa:auth:recovery-drill") != "isolated":
            raise RuntimeError("Redis AOF crash recovery lost isolated task/auth state")
        if recovered10.get("qa:auth:recovery-drill") is not None or recovered11.get("rgb:progress:recovery-drill") is not None:
            raise RuntimeError("Redis DB namespace isolation failed after restart")
        ttl_values = [recovered10.ttl(key) for key in values]
        if any(ttl <= 0 or ttl > 300 for ttl in ttl_values):
            raise RuntimeError("Recovered Redis task keys lost bounded TTL")
        aof = data / "appendonly.aof"
        if not aof.is_file() or aof.stat().st_size == 0:
            raise RuntimeError("Redis AOF evidence missing after restart")
        result = {
            "gate": "PASS",
            "startedAt": utc_now(),
            "durationSeconds": round(time.monotonic() - started, 3),
            "port": args.port,
            "redisExecutable": str(executable),
            "aofBytes": aof.stat().st_size,
            "aofSha256": hashlib.sha256(aof.read_bytes()).hexdigest(),
            "crashRestartRecovery": "PASS",
            "serviceDownClassification": "PASS",
            "db10Db11NamespaceIsolation": "PASS",
            "domainProgressNamespaceIsolation": "PASS",
            "malformedProgressPayloadPreservedForApplicationClassification": "PASS",
            "boundedTtlRecovery": "PASS",
            "maxmemoryPolicy": "noeviction",
        }
    finally:
        if first:
            stop_server(first, crash=False)
        if second:
            stop_server(second, crash=False)
        deadline = time.monotonic() + 10
        while port_is_listening(args.port) and time.monotonic() < deadline:
            time.sleep(0.05)
        if port_is_listening(args.port):
            raise RuntimeError("Redis recovery drill left an orphan listener")
    result["orphanListenerCount"] = 0
    write_json(evidence / "redis-recovery-evidence.json", result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--redis-server", type=Path, required=True)
    parser.add_argument("--port", type=int, default=16379)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    result = run(parser.parse_args())
    print(f"REDIS_RECOVERY_DRILL={result['gate']}")
    print(f"REDIS_ORPHAN_LISTENER_COUNT={result['orphanListenerCount']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
