"""Cultivation weather HTTP clients (Open-Meteo / Visual Crossing).

纯外部 HTTP：不依赖 service 层校验/编排。映射与 integrate 仍在
``service.cultivation_external_data``。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, Optional, Tuple

import os
import threading
import time

import requests

# --- tiny in-memory TTL cache (inlined from weather_cache.py to reduce file count) ---

def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except Exception:
        return default


def is_vc_cache_enabled() -> bool:
    """是否启用气象 HTTP 结果缓存（ENABLE_WEATHER_CACHE，默认关）。"""
    return os.getenv("ENABLE_WEATHER_CACHE", "0").strip() in ("1", "true", "True", "yes", "YES")


def get_vc_cache_ttl_s() -> int:
    """气象缓存 TTL 秒数（WEATHER_CACHE_TTL_S，默认 1200）。"""
    return _env_int("WEATHER_CACHE_TTL_S", 20 * 60)


@dataclass
class _CacheEntry:
    expires_at: float
    value: Dict[str, Any]


class _InMemoryTTLCache:
    """A tiny in-memory TTL cache (process-local)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._data: Dict[Tuple[str, str, str], _CacheEntry] = {}

    def get(self, key: Tuple[str, str, str]) -> Optional[Dict[str, Any]]:
        now = time.time()
        with self._lock:
            ent = self._data.get(key)
            if not ent:
                return None
            if ent.expires_at <= now:
                self._data.pop(key, None)
                return None
            return ent.value

    def set(self, key: Tuple[str, str, str], value: Dict[str, Any], ttl_s: int) -> None:
        now = time.time()
        with self._lock:
            self._data[key] = _CacheEntry(expires_at=now + max(1, int(ttl_s)), value=value)


VC_WEATHER_CACHE = _InMemoryTTLCache()


class WeatherProviderError(Exception):
    pass


@dataclass
class WeatherQuery:
    location: str
    start: date
    end: date


class WeatherProvider:
    def fetch(self, q: WeatherQuery) -> Dict[str, Any]:
        raise NotImplementedError


class VisualCrossingProvider(WeatherProvider):
    """从 Visual Crossing Timeline API 拉取逐日气象。

    环境变量：
      - VISUAL_CROSSING_API_KEY：必填，API 密钥
      - VISUAL_CROSSING_BASE_URL：可选，API 根地址
      - WEATHER_HTTP_TIMEOUT_S：可选，HTTP 超时秒数（默认 20）
      - VISUAL_CROSSING_UNIT_GROUP：可选，单位组（默认 metric）
      - VISUAL_CROSSING_INCLUDE：可选，返回内容（默认 days）
      - VISUAL_CROSSING_ELEMENTS：可选，要素列表（逗号分隔）
      - VISUAL_CROSSING_LANG：可选，语言
      - VISUAL_CROSSING_TIMEZONE：可选，时区（如 Z）
      - VC_RANGE_SEGMENT_DAYS：可选，长区间分段天数（默认 30）

    输出：与 validate_weather 兼容的 dict（days[] 会映射为 daily[]）。
    """

    def __init__(self):
        from config.application_config import get_application_config

        # Visual Crossing API 密钥（未配置则 fetch 报错）
        self.api_key = (get_application_config().cultivation.visual_crossing_api_key or "").strip()
        self.base_url = os.getenv(
            "VISUAL_CROSSING_BASE_URL",
            "https://weather.visualcrossing.com/VisualCrossingWebServices/rest/services/timeline",
        ).rstrip("/")
        try:
            # 气象 HTTP 超时（秒）
            self.timeout_s = float(os.getenv("WEATHER_HTTP_TIMEOUT_S", "20"))
        except Exception:
            self.timeout_s = 20.0

        # 单位组 / 返回粒度
        self.unit_group = os.getenv("VISUAL_CROSSING_UNIT_GROUP", "metric").strip() or "metric"
        self.include = os.getenv("VISUAL_CROSSING_INCLUDE", "days").strip() or "days"

        # 默认精简要素，兼顾灌溉（ET0/ETc/雨量）与基础诊断，降低 API 费用
        default_elements = "tempmax,tempmin,temp,humidity,windspeed,precip,solarenergy,solarradiation"
        self.elements = os.getenv("VISUAL_CROSSING_ELEMENTS", default_elements).strip()

        self.lang = os.getenv("VISUAL_CROSSING_LANG", "").strip()
        self.timezone = os.getenv("VISUAL_CROSSING_TIMEZONE", "").strip()

    def fetch(self, q: WeatherQuery) -> Dict[str, Any]:
        if not self.api_key:
            raise WeatherProviderError("cultivation.visual-crossing-api-key 未配置")

        # Prefer caching by full requested range.
        cache_key = (q.location, q.start.isoformat(), q.end.isoformat())
        if is_vc_cache_enabled():
            cached = VC_WEATHER_CACHE.get(cache_key)
            if isinstance(cached, dict):
                cached = dict(cached)
                cached.setdefault("cache", {})
                try:
                    cached["cache"]["hit"] = True
                    cached["cache"]["ttl_s"] = get_vc_cache_ttl_s()
                except Exception:
                    pass
                return cached

        # 长区间分段拉取，降低单次 Timeline 请求成本（VC_RANGE_SEGMENT_DAYS，默认 30）
        segment_days = _env_int("VC_RANGE_SEGMENT_DAYS", 30)
        if segment_days < 5:
            segment_days = 5

        params_base = {
            "unitGroup": self.unit_group,
            "include": self.include,
            "key": self.api_key,
            "contentType": "json",
        }
        if self.elements:
            params_base["elements"] = self.elements
        if self.lang:
            params_base["lang"] = self.lang
        if self.timezone:
            params_base["timezone"] = self.timezone

        # Helper: fetch one segment
        def _fetch_segment(seg_start: date, seg_end: date) -> Dict[str, Any]:
            url = f"{self.base_url}/{q.location}/{seg_start.isoformat()}/{seg_end.isoformat()}"
            resp = requests.get(url, params=params_base, timeout=self.timeout_s)
            if resp.status_code != 200:
                raise WeatherProviderError(f"VisualCrossing 请求失败 status={resp.status_code} body={resp.text[:300]}")
            data = resp.json()
            if not isinstance(data, dict):
                raise WeatherProviderError("VisualCrossing 返回不是 JSON 对象")
            return data

        # Segment loop
        cur = q.start
        merged_days: list[dict] = []
        head: Dict[str, Any] | None = None
        while cur <= q.end:
            seg_end = cur.toordinal() + segment_days - 1
            seg_end = date.fromordinal(min(seg_end, q.end.toordinal()))
            seg = _fetch_segment(cur, seg_end)
            if head is None:
                head = seg
            days = seg.get("days")
            if isinstance(days, list):
                merged_days.extend([d for d in days if isinstance(d, dict)])
            cur = date.fromordinal(seg_end.toordinal() + 1)

        if head is None:
            head = {}

        # De-duplicate by datetime/date
        seen = set()
        deduped: list[dict] = []
        for d in merged_days:
            k = d.get("datetime") or d.get("date") or d.get("datetimeEpoch")
            if k in seen:
                continue
            seen.add(k)
            deduped.append(d)

        out: Dict[str, Any] = dict(head)
        out["days"] = deduped
        out.setdefault("source", "visualcrossing")
        out.setdefault("location", q.location)
        out.setdefault("range", {})
        try:
            out["range"] = {"start": q.start.isoformat(), "end": q.end.isoformat(), "segment_days": segment_days}
        except Exception:
            pass

        if is_vc_cache_enabled():
            try:
                ttl_s = get_vc_cache_ttl_s()
                VC_WEATHER_CACHE.set(cache_key, out, ttl_s=ttl_s)
                out.setdefault("cache", {})
                out["cache"]["hit"] = False
                out["cache"]["ttl_s"] = ttl_s
            except Exception:
                pass

        return out


class OpenMeteoProvider(WeatherProvider):
    """从 Open-Meteo 拉取气象（预报 + 历史）。

    - 预报 API：https://api.open-meteo.com/v1/forecast
    - 历史 API：https://archive-api.open-meteo.com/v1/archive
    - 同时请求 hourly / daily，用于构造内部逐日序列

    环境变量：
      - OPEN_METEO_FORECAST_BASE_URL：可选，预报 API 根地址
      - OPEN_METEO_ARCHIVE_BASE_URL：可选，历史 API 根地址
      - OPEN_METEO_TIMEZONE：可选，时区（默认 auto）
      - OPEN_METEO_MODELS：可选，数值模式（默认 cma_grapes_global）
      - WEATHER_HTTP_TIMEOUT_S：可选，HTTP 超时秒数（与 VC 共用，默认 20）
    """

    def __init__(self) -> None:
        # Open-Meteo 预报 / 历史 API 根地址
        self.forecast_base_url = (os.getenv("OPEN_METEO_FORECAST_BASE_URL", "https://api.open-meteo.com/v1/forecast")).rstrip("/")
        self.archive_base_url = (os.getenv("OPEN_METEO_ARCHIVE_BASE_URL", "https://archive-api.open-meteo.com/v1/archive")).rstrip("/")
        # 时区与数值模式
        self.timezone = os.getenv("OPEN_METEO_TIMEZONE", "auto").strip() or "auto"
        self.models = os.getenv("OPEN_METEO_MODELS", "cma_grapes_global").strip() or "cma_grapes_global"
        try:
            self.timeout_s = float(os.getenv("WEATHER_HTTP_TIMEOUT_S", "20"))
        except Exception:
            self.timeout_s = 20.0

    def fetch(self, q: WeatherQuery) -> Dict[str, Any]:
        # Open-Meteo needs lat/lon. Accept q.location as "lat,lon".
        try:
            lat_s, lon_s = [x.strip() for x in str(q.location).split(",", 1)]
            lat = float(lat_s)
            lon = float(lon_s)
        except Exception:
            raise WeatherProviderError("Open-Meteo 需要 location=lat,lon")

        cache_key = (f"openmeteo:{lat},{lon}", q.start.isoformat(), q.end.isoformat())
        if is_vc_cache_enabled():
            cached = VC_WEATHER_CACHE.get(cache_key)
            if isinstance(cached, dict):
                cached = dict(cached)
                cached.setdefault("cache", {})
                cached["cache"]["hit"] = True
                cached["cache"]["ttl_s"] = get_vc_cache_ttl_s()
                return cached

        # Decide endpoint: if end <= today+15, forecast; else archive for past window.
        today = date.today()
        use_archive = q.end < today
        base_url = self.archive_base_url if use_archive else self.forecast_base_url

        params = {
            "latitude": lat,
            "longitude": lon,
            "start_date": q.start.isoformat(),
            "end_date": q.end.isoformat(),
            "timezone": self.timezone,
            "models": self.models,
            # hourly
            "hourly": "temperature_2m,precipitation,windspeed_10m,relative_humidity_2m,shortwave_radiation",
            # daily
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,windspeed_10m_max,shortwave_radiation_sum",
        }

        try:
            resp = requests.get(base_url, params=params, timeout=self.timeout_s)
            resp.raise_for_status()
        except Exception as e:
            # 统一转为 ExternalDataError，避免网络/代理导致整个服务 500
            raise WeatherProviderError(f"Open-Meteo 请求失败: {e}")

        data = resp.json()
        if not isinstance(data, dict):
            raise WeatherProviderError("Open-Meteo 返回不是 JSON 对象")

        out: Dict[str, Any] = {
            "source": "openmeteo",
            "location": f"{lat},{lon}",
            "raw": data,
            "hourly": data.get("hourly"),
            "daily": data.get("daily"),
            "timezone": data.get("timezone") or self.timezone,
        }

        if is_vc_cache_enabled():
            try:
                ttl_s = get_vc_cache_ttl_s()
                VC_WEATHER_CACHE.set(cache_key, out, ttl_s=ttl_s)
                out.setdefault("cache", {})
                out["cache"]["hit"] = False
                out["cache"]["ttl_s"] = ttl_s
            except Exception:
                pass

        return out


def get_weather_provider(provider_name: str | None = None) -> Optional[WeatherProvider]:
    """按名称选择气象 Provider。

    - 默认读 ApplicationConfig.cultivation.weather_provider（默认 openmeteo）
    - 也可传入 provider_name（并发安全）
    - 支持：openmeteo / open-meteo / om；visualcrossing / vc
    """
    from config.application_config import get_application_config

    provider = (
        provider_name or get_application_config().cultivation.weather_provider or "openmeteo"
    ).strip().lower()
    if provider in ("openmeteo", "open-meteo", "om"):
        return OpenMeteoProvider()
    if provider in ("visualcrossing", "vc"):
        return VisualCrossingProvider()
    return OpenMeteoProvider()


