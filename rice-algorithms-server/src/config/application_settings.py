"""application.yml 对应的强类型叶子配置 + 组合根 ApplicationConfig。

组合关系（对齐 YAML）::

    ApplicationConfig
    ├── server: ServerSettings
    ├── spring: SpringConfig
    │   ├── application: ApplicationRuntimeSettings
    │   ├── cache: CacheSettings
    │   ├── datasource: DataSourceSettings
    │   ├── data: SpringDataConfig
    │   │   └── redis: RedisSettings
    │   ├── geoserver: GeoServerSettings
    │   └── logging: LoggingSettings
    ├── cultivation: CultivationSettings   # 业务域
    └── satellite: SatelliteSettings       # 业务域
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote_plus


# ── 叶子：server ────────────────────────────────────────────


@dataclass(frozen=True)
class ServerSettings:
    address: str = "0.0.0.0"
    port: int = 18088


# ── 叶子：spring.* ──────────────────────────────────────────


@dataclass(frozen=True)
class RateLimitSettings:
    """全站 HTTP 限流（spring.application.rate-limit）。"""

    enabled: bool = False
    ip_per_min: int = 60
    global_per_min: int = 600
    heavy_ip_per_min: int = 10
    exempt_paths: tuple[str, ...] = (
        "/system/health",
        "/system/live",
        "/system/ready",
        "/system/identity",
        "/cultivation/health",
        "/docs",
        "/openapi.json",
        "/redoc",
    )
    heavy_path_markers: tuple[str, ...] = ()


@dataclass(frozen=True)
class ApplicationRuntimeSettings:
    """spring.application（含算法侧扩展键）。"""

    name: str = "rice-algorithms-server"
    env: str = "development"
    max_upload_bytes: int = 1_073_741_824
    fast_mode: bool = False
    pregenerate_all_artifacts: bool = True
    rate_limit: RateLimitSettings = field(default_factory=RateLimitSettings)


@dataclass(frozen=True)
class CacheSettings:
    type: str = "memory"
    progress_ttl_seconds: int = 86_400

    def normalized_type(self) -> str:
        raw = (self.type or "memory").strip().lower()
        if raw in {"redis", "remote"}:
            return "redis"
        if raw in {"memory", "mem", "inmemory", "in-memory"}:
            return "memory"
        return "memory"


@dataclass(frozen=True)
class DataSourceSettings:
    url: str = ""
    username: str = ""
    password: str = ""
    driver: str = "asyncpg"
    host: str = ""
    port: int = 5432
    database: str = ""

    def compose_url(self, *, async_driver: bool = False) -> str:
        direct = (self.url or "").strip()
        if direct:
            if async_driver:
                return _to_asyncpg_url(direct)
            return direct
        if not all(
            str(v).strip()
            for v in (self.host, self.port, self.username, self.database)
        ):
            return ""
        driver = (self.driver or "asyncpg").strip()
        if async_driver:
            driver = "asyncpg"
        user = quote_plus(str(self.username))
        password = quote_plus(str(self.password or ""))
        return (
            f"postgresql+{driver}://{user}:{password}"
            f"@{self.host}:{int(self.port)}/{self.database}"
        )


@dataclass(frozen=True)
class RedisSettings:
    host: str = ""
    port: int = 6379
    password: str = ""
    database: int = 0
    timeout: str = "10s"
    url: str = ""

    def socket_timeout_sec(self) -> float:
        return _parse_duration_seconds(self.timeout, default=10.0)

    def resolved_url(self) -> str:
        direct = (self.url or "").strip()
        if direct:
            return direct
        if not (self.host or "").strip():
            return ""
        auth = ""
        if self.password:
            auth = f":{quote_plus(str(self.password))}@"
        return f"redis://{auth}{self.host}:{int(self.port)}/{int(self.database)}"


@dataclass(frozen=True)
class GeoServerSettings:
    enabled: bool = True
    base_url: str = "http://localhost:8080/geoserver"
    user: str = "admin"
    password: str = ""
    workspace: str = "rice_algorithm_server"
    wms_version: str = "1.3.0"
    timeout_sec: float = 30.0
    auto_publish: bool = True

    @property
    def rest_base(self) -> str:
        return f"{self.base_url.rstrip('/')}/rest"

    @property
    def wms_base_url(self) -> str:
        return f"{self.base_url.rstrip('/')}/{self.workspace}/wms"


@dataclass(frozen=True)
class LoggingSettings:
    root_level: str = "INFO"


@dataclass(frozen=True)
class RustFsSettings:
    """spring.rust-fs：与 Java rust-fs.client 对齐的对象存储（MinIO/RustFS）。"""

    endpoint: str = ""
    access_key: str = ""
    secret_key: str = ""
    bucket_name: str = "smart-rice-images"
    region: str = "us-east-1"


@dataclass(frozen=True)
class SpringDataConfig:
    """spring.data.*"""

    redis: RedisSettings = field(default_factory=RedisSettings)


@dataclass(frozen=True)
class SpringConfig:
    """spring.* 基础设施组合。"""

    application: ApplicationRuntimeSettings = field(
        default_factory=ApplicationRuntimeSettings
    )
    cache: CacheSettings = field(default_factory=CacheSettings)
    datasource: DataSourceSettings = field(default_factory=DataSourceSettings)
    data: SpringDataConfig = field(default_factory=SpringDataConfig)
    geoserver: GeoServerSettings = field(default_factory=GeoServerSettings)
    rust_fs: RustFsSettings = field(default_factory=RustFsSettings)
    logging: LoggingSettings = field(default_factory=LoggingSettings)


# ── 叶子：业务域 ────────────────────────────────────────────


@dataclass(frozen=True)
class CultivationSettings:
    weather_provider: str = "openmeteo"
    allow_local_task_store: bool = False
    visual_crossing_api_key: str = ""


@dataclass(frozen=True)
class SatelliteSettings:
    amap_web_service_key: str = ""


# ── 组合根 ──────────────────────────────────────────────────


@dataclass(frozen=True)
class ApplicationConfig:
    """统一应用配置根：server + spring（组合）+ 业务域。

    业务代码应通过 ``get_application_config()`` 获取本对象，禁止再拆散读 YAML/ENV。
    """

    server: ServerSettings = field(default_factory=ServerSettings)
    spring: SpringConfig = field(default_factory=SpringConfig)
    cultivation: CultivationSettings = field(default_factory=CultivationSettings)
    satellite: SatelliteSettings = field(default_factory=SatelliteSettings)
    config_path: Path | None = None

    # ── 组合内便捷访问（保持调用方扁平，不破坏 spring 组合结构）──

    @property
    def application(self) -> ApplicationRuntimeSettings:
        return self.spring.application

    @property
    def cache(self) -> CacheSettings:
        return self.spring.cache

    @property
    def datasource(self) -> DataSourceSettings:
        return self.spring.datasource

    @property
    def redis(self) -> RedisSettings:
        return self.spring.data.redis

    @property
    def geoserver(self) -> GeoServerSettings:
        return self.spring.geoserver

    @property
    def rust_fs(self) -> RustFsSettings:
        return self.spring.rust_fs

    @property
    def logging(self) -> LoggingSettings:
        return self.spring.logging

    # ── 常用派生 ────────────────────────────────────────────

    @property
    def service_name(self) -> str:
        return self.application.name

    @property
    def env(self) -> str:
        return self.application.env

    @property
    def is_production(self) -> bool:
        return self.application.env == "production"

    @property
    def fast_mode(self) -> bool:
        return self.application.fast_mode

    @property
    def pregenerate_all_artifacts(self) -> bool:
        return self.application.pregenerate_all_artifacts

    @property
    def max_upload_bytes(self) -> int:
        return self.application.max_upload_bytes

    @property
    def progress_cache_type(self) -> str:
        return self.cache.normalized_type()

    @property
    def progress_ttl_seconds(self) -> int:
        return self.cache.progress_ttl_seconds

    def database_url(self, *, async_driver: bool = False) -> str:
        return self.datasource.compose_url(async_driver=async_driver)

    def redis_url(self) -> str:
        return self.redis.resolved_url()


def _to_asyncpg_url(url: str) -> str:
    raw = url.strip()
    if raw.startswith("postgresql+psycopg2://"):
        return "postgresql+asyncpg://" + raw[len("postgresql+psycopg2://") :]
    if raw.startswith("postgresql://"):
        return "postgresql+asyncpg://" + raw[len("postgresql://") :]
    if raw.startswith("postgres://"):
        return "postgresql+asyncpg://" + raw[len("postgres://") :]
    return raw


def _parse_duration_seconds(raw: str, *, default: float) -> float:
    text = (raw or "").strip().lower()
    if not text:
        return default
    try:
        if text.endswith("ms"):
            return max(0.001, float(text[:-2]) / 1000.0)
        if text.endswith("s"):
            return max(0.001, float(text[:-1]))
        if text.endswith("m"):
            return max(0.001, float(text[:-1]) * 60.0)
        return max(0.001, float(text))
    except ValueError:
        return default
