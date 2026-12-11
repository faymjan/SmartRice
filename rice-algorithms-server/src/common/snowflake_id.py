"""雪花 ID 生成（Hutool / Twitter 布局兼容）— 全服务统一入口。

Layout: 1 sign + 41 timestamp(ms) + 5 datacenter + 5 worker + 12 sequence.
Epoch matches Hutool default (1288834974657).

Worker / datacenter（0..31）优先读：
  SATELLITE_SNOWFLAKE_WORKER_ID / SATELLITE_SNOWFLAKE_DATACENTER_ID
  其次 RICE_SNOWFLAKE_WORKER_ID / RICE_SNOWFLAKE_DATACENTER_ID
  默认均为 1。

域内 `service/*/infra/snowflake.py` 仅作薄重导出，业务请：
  ``from common.snowflake_id import next_snowflake_id, next_snowflake_id_str``
"""
from __future__ import annotations

import os
import threading
import time

_EPOCH_MS = 1288834974657
_WORKER_BITS = 5
_DATACENTER_BITS = 5
_SEQUENCE_BITS = 12

_MAX_WORKER_ID = (1 << _WORKER_BITS) - 1
_MAX_DATACENTER_ID = (1 << _DATACENTER_BITS) - 1
_MAX_SEQUENCE = (1 << _SEQUENCE_BITS) - 1

_WORKER_SHIFT = _SEQUENCE_BITS
_DATACENTER_SHIFT = _SEQUENCE_BITS + _WORKER_BITS
_TIMESTAMP_SHIFT = _SEQUENCE_BITS + _WORKER_BITS + _DATACENTER_BITS


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


class SnowflakeGenerator:
    def __init__(self, worker_id: int, datacenter_id: int) -> None:
        if not 0 <= worker_id <= _MAX_WORKER_ID:
            raise ValueError(f"worker_id must be 0..{_MAX_WORKER_ID}, got {worker_id}")
        if not 0 <= datacenter_id <= _MAX_DATACENTER_ID:
            raise ValueError(f"datacenter_id must be 0..{_MAX_DATACENTER_ID}, got {datacenter_id}")
        self._worker_id = worker_id
        self._datacenter_id = datacenter_id
        self._lock = threading.Lock()
        self._last_timestamp_ms = -1
        self._sequence = 0

    def next_id(self) -> int:
        with self._lock:
            ts = self._current_millis()
            if ts < self._last_timestamp_ms:
                ts = self._wait_next_millis(self._last_timestamp_ms)
            if ts == self._last_timestamp_ms:
                self._sequence = (self._sequence + 1) & _MAX_SEQUENCE
                if self._sequence == 0:
                    ts = self._wait_next_millis(self._last_timestamp_ms)
            else:
                self._sequence = 0
            self._last_timestamp_ms = ts
            return (
                ((ts - _EPOCH_MS) << _TIMESTAMP_SHIFT)
                | (self._datacenter_id << _DATACENTER_SHIFT)
                | (self._worker_id << _WORKER_SHIFT)
                | self._sequence
            )

    def next_id_str(self) -> str:
        return str(self.next_id())

    @staticmethod
    def _current_millis() -> int:
        return int(time.time() * 1000)

    @staticmethod
    def _wait_next_millis(last_ts: int) -> int:
        ts = SnowflakeGenerator._current_millis()
        while ts <= last_ts:
            ts = SnowflakeGenerator._current_millis()
        return ts


_generator: SnowflakeGenerator | None = None
_generator_lock = threading.Lock()


def get_snowflake_generator() -> SnowflakeGenerator:
    global _generator
    if _generator is not None:
        return _generator
    with _generator_lock:
        if _generator is None:
            worker = max(
                0,
                min(
                    31,
                    _env_int(
                        "SATELLITE_SNOWFLAKE_WORKER_ID",
                        _env_int("RICE_SNOWFLAKE_WORKER_ID", 1),
                    ),
                ),
            )
            datacenter = max(
                0,
                min(
                    31,
                    _env_int(
                        "SATELLITE_SNOWFLAKE_DATACENTER_ID",
                        _env_int("RICE_SNOWFLAKE_DATACENTER_ID", 1),
                    ),
                ),
            )
            _generator = SnowflakeGenerator(worker_id=worker, datacenter_id=datacenter)
        return _generator


def next_snowflake_id() -> int:
    return get_snowflake_generator().next_id()


def next_snowflake_id_str() -> str:
    return get_snowflake_generator().next_id_str()
