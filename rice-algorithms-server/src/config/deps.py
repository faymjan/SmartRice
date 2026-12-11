"""
数据存储依赖与单例。

业务请::

    from config.deps import get_pg_db, get_redis_db
    from config.deps import is_pg_available, open_session, open_isolated_session

同步栈：PgDBConfig（psycopg2）。
异步栈：单一 SQLAlchemy async engine（卫星/UAV 共用，禁止各域再 create_async_engine）。

连接参数来自 ApplicationConfig（application.yml），禁止硬编码密钥。
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Optional

from config.pg_config import PgDBConfig, load_pg_settings
from config.redis_config import RedisDBConfig, load_redis_settings

logger = logging.getLogger(__name__)

_pg_db_config: Optional[PgDBConfig] = None
_redis_db_config: Optional[RedisDBConfig] = None

_async_engine = None
_async_session_factory = None
_async_pg_available = False
_async_init_done = False
_async_probe_cache: dict[str, dict] | None = None

_SATELLITE_TABLES = (
    "alg_analysis_run",
    "alg_run_output",
    "alg_map_publish",
)
_UAV_TABLES = (
    "alg_uav_analysis_run",
    "alg_uav_run_output",
    "alg_uav_map_publish",
)


def get_pg_db_config() -> PgDBConfig:
    global _pg_db_config
    if _pg_db_config is None:
        _pg_db_config = PgDBConfig.from_config()
    return _pg_db_config


def get_redis_db_config() -> RedisDBConfig:
    global _redis_db_config
    if _redis_db_config is None:
        _redis_db_config = RedisDBConfig.from_config()
    return _redis_db_config


def get_pg_db() -> PgDBConfig:
    """Depends(get_pg_db)：注入 PostgreSQL 同步连接池。"""
    return get_pg_db_config()


def get_redis_db() -> RedisDBConfig:
    """Depends(get_redis_db)：注入 Redis 客户端封装。"""
    return get_redis_db_config()


def _async_database_url() -> str:
    from config.application_config import get_application_config

    return get_application_config().database_url(async_driver=True)


def _ensure_async_engine() -> None:
    """懒加载唯一 async engine（进程内单例）。"""
    global _async_engine, _async_session_factory, _async_pg_available, _async_init_done

    if _async_init_done:
        return
    _async_init_done = True

    db_url = _async_database_url()
    if not db_url:
        logger.warning("Async PG: database URL not set — unavailable")
        _async_pg_available = False
        return

    try:
        from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

        _async_engine = create_async_engine(
            db_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            echo=False,
        )
        _async_session_factory = async_sessionmaker(
            _async_engine, class_=AsyncSession, expire_on_commit=False
        )
        _async_pg_available = True
        logger.info("Async PG engine initialized (shared via config.deps)")
    except Exception as exc:
        logger.error("Async PG init failed: %s", exc)
        _async_engine = None
        _async_session_factory = None
        _async_pg_available = False


def is_pg_available() -> bool:
    """异步 PG 是否可用（卫星/UAV 会话共用）。"""
    _ensure_async_engine()
    return bool(_async_pg_available and _async_session_factory is not None)


@asynccontextmanager
async def open_session() -> AsyncIterator[Any]:
    """共享 async session；不可用时 yield None。"""
    _ensure_async_engine()
    if not is_pg_available() or _async_session_factory is None:
        yield None
        return
    async with _async_session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


@asynccontextmanager
async def open_isolated_session() -> AsyncIterator[Any]:
    """独立短生命周期 engine（worker 线程 asyncio.run 用）。"""
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    db_url = _async_database_url()
    if not db_url:
        yield None
        return

    engine = create_async_engine(
        db_url,
        pool_pre_ping=True,
        pool_size=1,
        max_overflow=0,
        echo=False,
    )
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    try:
        async with factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise
    finally:
        await engine.dispose()


async def probe_pg_tables(
    table_names: tuple[str, ...],
    *,
    cache_key: str,
    refresh: bool = False,
) -> dict:
    """探活：SELECT 1 + 检查 public 下表是否齐全。"""
    global _async_probe_cache

    if _async_probe_cache is None:
        _async_probe_cache = {}

    if not refresh and cache_key in _async_probe_cache:
        return dict(_async_probe_cache[cache_key])

    import sqlalchemy

    if not is_pg_available():
        result = {
            "pg": False,
            "configured": bool(_async_database_url()),
            "tables_ready": False,
        }
        _async_probe_cache[cache_key] = result
        return dict(result)

    try:
        async with open_session() as session:
            if session is None:
                result = {"pg": False, "configured": True, "tables_ready": False}
                _async_probe_cache[cache_key] = result
                return dict(result)
            await session.execute(sqlalchemy.text("SELECT 1"))
            placeholders = ", ".join(f"'{name}'" for name in table_names)
            row = (
                await session.execute(
                    sqlalchemy.text(
                        f"""
                        SELECT COUNT(*) AS cnt
                        FROM information_schema.tables
                        WHERE table_schema = 'public'
                          AND table_name IN ({placeholders})
                        """
                    )
                )
            ).one()
            tables_ready = int(row.cnt) == len(table_names)
            result = {"pg": True, "configured": True, "tables_ready": tables_ready}
            _async_probe_cache[cache_key] = result
            return dict(result)
    except Exception as exc:
        logger.warning("PG probe failed (%s): %s", cache_key, exc)
        result = {"pg": False, "configured": True, "tables_ready": False}
        _async_probe_cache[cache_key] = result
        return dict(result)


async def probe_satellite_pg(*, refresh: bool = False) -> dict:
    return await probe_pg_tables(_SATELLITE_TABLES, cache_key="satellite", refresh=refresh)


async def probe_uav_pg(*, refresh: bool = False) -> dict:
    return await probe_pg_tables(_UAV_TABLES, cache_key="uav", refresh=refresh)


def reset_pg_db_config() -> None:
    """测试或热重载：关闭并清空 PostgreSQL 同步单例。"""
    global _pg_db_config
    if _pg_db_config is not None:
        try:
            _pg_db_config.close_all_pool()
        finally:
            _pg_db_config = None


def reset_async_pg() -> None:
    """测试或热重载：关闭 async engine。"""
    global _async_engine, _async_session_factory, _async_pg_available, _async_init_done, _async_probe_cache
    engine = _async_engine
    _async_engine = None
    _async_session_factory = None
    _async_pg_available = False
    _async_init_done = False
    _async_probe_cache = None
    if engine is not None:
        try:
            import asyncio

            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop.create_task(engine.dispose())
            else:
                loop.run_until_complete(engine.dispose())
        except Exception:
            pass


def reset_redis_db_config() -> None:
    """测试或热重载：关闭并清空 Redis 单例。"""
    global _redis_db_config
    if _redis_db_config is not None:
        try:
            _redis_db_config.close()
        finally:
            _redis_db_config = None


def reset_all_db_configs() -> None:
    reset_pg_db_config()
    reset_async_pg()
    reset_redis_db_config()


__all__ = [
    "PgDBConfig",
    "RedisDBConfig",
    "get_pg_db",
    "get_pg_db_config",
    "get_redis_db",
    "get_redis_db_config",
    "is_pg_available",
    "load_pg_settings",
    "load_redis_settings",
    "open_isolated_session",
    "open_session",
    "probe_pg_tables",
    "probe_satellite_pg",
    "probe_uav_pg",
    "reset_all_db_configs",
    "reset_async_pg",
    "reset_pg_db_config",
    "reset_redis_db_config",
]
