"""从 application.yml 构建 ApplicationConfig；OS 环境变量覆盖 YAML。"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Callable, Mapping

from config.application_settings import (
    ApplicationConfig,
    ApplicationRuntimeSettings,
    CacheSettings,
    CultivationSettings,
    DataSourceSettings,
    GeoServerSettings,
    LoggingSettings,
    RateLimitSettings,
    RedisSettings,
    RustFsSettings,
    SatelliteSettings,
    ServerSettings,
    SpringConfig,
    SpringDataConfig,
)

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore


def _as_bool(value: Any, *, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text == "":
        return default
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    return default


def _as_int(value: Any, *, default: int) -> int:
    if value is None or str(value).strip() == "":
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _as_float(value: Any, *, default: float) -> float:
    if value is None or str(value).strip() == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_str(value: Any, *, default: str = "") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text != "" else default


def _as_str_tuple(value: Any, *, default: tuple[str, ...]) -> tuple[str, ...]:
    if value is None:
        return default
    if isinstance(value, str):
        parts = [p.strip() for p in value.split(",") if p.strip()]
        return tuple(parts) if parts else default
    if isinstance(value, (list, tuple)):
        parts = [str(x).strip() for x in value if str(x).strip()]
        return tuple(parts) if parts else default
    return default


def _load_rate_limit(app_raw: Mapping[str, Any]) -> RateLimitSettings:
    rl_raw = _section(app_raw, "rate-limit")
    if not rl_raw:
        rl_raw = _section(app_raw, "rate_limit")
    defaults = RateLimitSettings()
    return RateLimitSettings(
        enabled=_env_or(
            _pick(rl_raw, "enabled"),
            "ENABLE_RATE_LIMIT",
            lambda v: _as_bool(v, default=defaults.enabled),
        ),
        ip_per_min=_env_or(
            _pick(rl_raw, "ip-per-min", "ip_per_min"),
            "RATE_LIMIT_IP_PER_MIN",
            lambda v: _as_int(v, default=defaults.ip_per_min),
        ),
        global_per_min=_env_or(
            _pick(rl_raw, "global-per-min", "global_per_min"),
            "RATE_LIMIT_GLOBAL_PER_MIN",
            lambda v: _as_int(v, default=defaults.global_per_min),
        ),
        heavy_ip_per_min=_env_or(
            _pick(rl_raw, "heavy-ip-per-min", "heavy_ip_per_min"),
            "RATE_LIMIT_HEAVY_IP_PER_MIN",
            lambda v: _as_int(v, default=defaults.heavy_ip_per_min),
        ),
        exempt_paths=_env_or(
            _pick(rl_raw, "exempt-paths", "exempt_paths"),
            "RATE_LIMIT_EXEMPT_PATHS",
            lambda v: _as_str_tuple(v, default=defaults.exempt_paths),
        ),
        heavy_path_markers=_as_str_tuple(
            _pick(rl_raw, "heavy-path-markers", "heavy_path_markers"),
            default=defaults.heavy_path_markers,
        ),
    )


def _section(data: Mapping[str, Any], *keys: str) -> dict[str, Any]:
    cur: Any = data
    for key in keys:
        if not isinstance(cur, Mapping) or key not in cur:
            return {}
        cur = cur[key]
    return dict(cur) if isinstance(cur, Mapping) else {}


def _pick(section: Mapping[str, Any], *names: str) -> Any:
    for name in names:
        if name in section and section[name] is not None:
            return section[name]
    return None


def _env(name: str) -> str | None:
    if name not in os.environ:
        return None
    return os.environ[name]


def _env_or(yaml_value: Any, env_name: str, coerce: Callable[[Any], Any]) -> Any:
    """OS 环境变量优先；未设置则用 YAML（再经 coerce）。"""
    raw = _env(env_name)
    if raw is not None:
        return coerce(raw)
    return coerce(yaml_value)


def load_yaml_mapping(path: Path) -> dict[str, Any]:
    if yaml is None:
        raise RuntimeError("PyYAML 未安装，请执行: pip install pyyaml")
    with path.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise RuntimeError(f"YAML 根节点必须为 mapping: {path}")
    return data


def build_application_config(
    data: Mapping[str, Any],
    *,
    config_path: Path | None = None,
) -> ApplicationConfig:
    """将 YAML mapping + OS env 合并为组合根 ApplicationConfig。"""
    server_raw = _section(data, "server")
    app_raw = _section(data, "spring", "application")
    cache_raw = _section(data, "spring", "cache")
    ds_raw = _section(data, "spring", "datasource")
    redis_raw = _section(data, "spring", "data", "redis")
    gs_raw = _section(data, "spring", "geoserver")
    rust_fs_raw = _section(data, "spring", "rust-fs", "client")
    if not rust_fs_raw:
        rust_fs_raw = _section(data, "spring", "rust-fs")
    log_raw = _section(data, "spring", "logging", "level")
    cult_raw = _section(data, "cultivation")
    sat_raw = _section(data, "satellite")

    server = ServerSettings(
        address=_env_or(
            _pick(server_raw, "address", "host"),
            "RICE_ALGORITHMS_HOST",
            lambda v: _as_str(v, default="0.0.0.0"),
        ),
        port=_env_or(
            _pick(server_raw, "port"),
            "RICE_ALGORITHMS_PORT",
            lambda v: _as_int(v, default=18088),
        ),
    )

    spring = SpringConfig(
        application=ApplicationRuntimeSettings(
            name=_as_str(_pick(app_raw, "name"), default="rice-algorithms-server"),
            env=_env_or(
                _pick(app_raw, "env"),
                "SMART_ENV",
                lambda v: _as_str(v, default="development").lower(),
            ),
            max_upload_bytes=_env_or(
                _pick(app_raw, "max-upload-bytes", "max_upload_bytes"),
                "MAX_UPLOAD_BYTES",
                lambda v: _as_int(v, default=1_073_741_824),
            ),
            fast_mode=_env_or(
                _pick(app_raw, "fast-mode", "fast_mode"),
                "FAST_MODE",
                lambda v: _as_bool(v, default=False),
            ),
            pregenerate_all_artifacts=_env_or(
                _pick(app_raw, "pregenerate-all-artifacts", "pregenerate_all_artifacts"),
                "PREGENERATE_ALL_ARTIFACTS",
                lambda v: _as_bool(v, default=True),
            ),
            rate_limit=_load_rate_limit(app_raw),
        ),
        cache=CacheSettings(
            type=_env_or(
                _pick(cache_raw, "type"),
                "CACHE_TYPE",
                lambda v: _as_str(v, default="memory").lower(),
            ),
            progress_ttl_seconds=_env_or(
                _pick(cache_raw, "progress-ttl-seconds", "progress_ttl_seconds"),
                "PROGRESS_TTL_SECONDS",
                lambda v: _as_int(v, default=86_400),
            ),
        ),
        datasource=DataSourceSettings(
            url=_env_or(
                _pick(ds_raw, "url"),
                "RICE_ALGORITHMS_DATABASE_URL",
                lambda v: _as_str(v, default=""),
            ),
            username=_env_or(
                _pick(ds_raw, "username", "user"),
                "RICE_ALGORITHMS_DB_USER",
                lambda v: _as_str(v, default=""),
            ),
            password=_env_or(
                _pick(ds_raw, "password"),
                "RICE_ALGORITHMS_DB_PASSWORD",
                lambda v: _as_str(v, default=""),
            ),
            driver=_env_or(
                _pick(ds_raw, "driver"),
                "RICE_ALGORITHMS_DB_DRIVER",
                lambda v: _as_str(v, default="asyncpg"),
            ),
            host=_env_or(
                _pick(ds_raw, "host"),
                "RICE_ALGORITHMS_DB_HOST",
                lambda v: _as_str(v, default=""),
            ),
            port=_env_or(
                _pick(ds_raw, "port"),
                "RICE_ALGORITHMS_DB_PORT",
                lambda v: _as_int(v, default=5432),
            ),
            database=_env_or(
                _pick(ds_raw, "database", "name"),
                "RICE_ALGORITHMS_DB_NAME",
                lambda v: _as_str(v, default=""),
            ),
        ),
        data=SpringDataConfig(
            redis=RedisSettings(
                host=_env_or(
                    _pick(redis_raw, "host"),
                    "REDIS_HOST",
                    lambda v: _as_str(v, default=""),
                ),
                port=_env_or(
                    _pick(redis_raw, "port"),
                    "REDIS_PORT",
                    lambda v: _as_int(v, default=6379),
                ),
                password=_env_or(
                    _pick(redis_raw, "password"),
                    "REDIS_PASSWORD",
                    lambda v: _as_str(v, default=""),
                ),
                database=_env_or(
                    _pick(redis_raw, "database", "db"),
                    "REDIS_DB",
                    lambda v: _as_int(v, default=0),
                ),
                timeout=_as_str(_pick(redis_raw, "timeout"), default="10s"),
                url=_env_or(
                    _pick(redis_raw, "url"),
                    "REDIS_URL",
                    lambda v: _as_str(v, default=""),
                ),
            ),
        ),
        geoserver=GeoServerSettings(
            enabled=_env_or(
                _pick(gs_raw, "enabled"),
                "GEOSERVER_ENABLED",
                lambda v: _as_bool(v, default=True),
            ),
            base_url=_env_or(
                _pick(gs_raw, "base-url", "base_url"),
                "GEOSERVER_BASE_URL",
                lambda v: _as_str(v, default="http://localhost:8080/geoserver").rstrip(
                    "/"
                ),
            ),
            user=_env_or(
                _pick(gs_raw, "user"),
                "GEOSERVER_USER",
                lambda v: _as_str(v, default="admin") or "admin",
            ),
            password=_env_or(
                _pick(gs_raw, "password"),
                "GEOSERVER_PASSWORD",
                lambda v: _as_str(v, default="geoserver"),
            ),
            workspace=_env_or(
                _pick(gs_raw, "workspace"),
                "GEOSERVER_WORKSPACE",
                lambda v: _as_str(v, default="rice_algorithm_server")
                or "rice_algorithm_server",
            ),
            wms_version=_env_or(
                _pick(gs_raw, "wms-version", "wms_version"),
                "GEOSERVER_WMS_VERSION",
                lambda v: _as_str(v, default="1.3.0") or "1.3.0",
            ),
            timeout_sec=_env_or(
                _pick(gs_raw, "timeout-sec", "timeout_sec"),
                "GEOSERVER_TIMEOUT_SEC",
                lambda v: _as_float(v, default=30.0),
            ),
            auto_publish=_env_or(
                _pick(gs_raw, "auto-publish", "auto_publish"),
                "AUTO_PUBLISH_WMS",
                lambda v: _as_bool(v, default=True),
            ),
        ),
        rust_fs=RustFsSettings(
            endpoint=_env_or(
                _pick(rust_fs_raw, "endpoint"),
                "RGB_S3_ENDPOINT",
                lambda v: _as_str(v, default=""),
            ),
            access_key=_env_or(
                _pick(rust_fs_raw, "access-key", "access_key"),
                "RGB_S3_ACCESS_KEY",
                lambda v: _as_str(v, default=""),
            ),
            secret_key=_env_or(
                _pick(rust_fs_raw, "secret-key", "secret_key"),
                "RGB_S3_SECRET_KEY",
                lambda v: _as_str(v, default=""),
            ),
            bucket_name=_env_or(
                _pick(rust_fs_raw, "bucket-name", "bucket_name"),
                "RGB_INPUT_BUCKET",
                lambda v: _as_str(v, default="smart-rice-images") or "smart-rice-images",
            ),
            region=_env_or(
                _pick(rust_fs_raw, "region"),
                "RGB_S3_REGION",
                lambda v: _as_str(v, default="us-east-1") or "us-east-1",
            ),
        ),
        logging=LoggingSettings(
            root_level=_env_or(
                _pick(log_raw, "root"),
                "LOG_LEVEL",
                lambda v: _as_str(v, default="INFO").upper(),
            ),
        ),
    )

    return ApplicationConfig(
        server=server,
        spring=spring,
        cultivation=CultivationSettings(
            weather_provider=_env_or(
                _pick(cult_raw, "weather-provider", "weather_provider"),
                "WEATHER_PROVIDER",
                lambda v: _as_str(v, default="openmeteo").lower(),
            ),
            allow_local_task_store=_env_or(
                _pick(cult_raw, "allow-local-task-store", "allow_local_task_store"),
                "ALLOW_LOCAL_TASK_STORE",
                lambda v: _as_bool(v, default=False),
            ),
            visual_crossing_api_key=_env_or(
                _pick(cult_raw, "visual-crossing-api-key", "visual_crossing_api_key"),
                "VISUAL_CROSSING_API_KEY",
                lambda v: _as_str(v, default=""),
            ),
        ),
        satellite=SatelliteSettings(
            amap_web_service_key=_env_or(
                _pick(sat_raw, "amap-web-service-key", "amap_web_service_key"),
                "AMAP_WEB_SERVICE_KEY",
                lambda v: _as_str(v, default=""),
            ),
        ),
        config_path=config_path,
    )


def resolve_application_yml(server_root: Path) -> Path | None:
    path = server_root / "application.yml"
    return path if path.is_file() else None


def load_application_config_from_disk(
    server_root: Path | None = None,
) -> ApplicationConfig:
    root = server_root or Path(__file__).resolve().parents[2]
    config_path = resolve_application_yml(root)
    if config_path is None:
        return build_application_config({}, config_path=None)
    data = load_yaml_mapping(config_path)
    return build_application_config(data, config_path=config_path.resolve())
