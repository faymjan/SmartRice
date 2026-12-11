"""
PostgreSQL 同步连接配置（psycopg2 连接池）。

连接参数来自 ApplicationConfig（application.yml → spring.datasource），禁止硬编码密钥。

韧性策略（远程库闲置断连常见）：
- TCP keepalive
- 取连接前 pre-ping（SELECT 1），坏连接丢弃并换新
- 业务异常为断连时 putconn(close=True)
- 支持 recreate_pool，供 health 探活失败后自愈
"""
from __future__ import annotations

import logging
import re
import threading
from contextlib import contextmanager
from typing import Any, List, Optional, Tuple
from urllib.parse import unquote, urlparse

logger = logging.getLogger(__name__)

# 远程 PG / 云 NAT 闲置掐断较常见；keepalive 需短于中间设备空闲超时
_DEFAULT_CONNECT_TIMEOUT = 3
_DEFAULT_KEEPALIVES_IDLE = 30
_DEFAULT_KEEPALIVES_INTERVAL = 10
_DEFAULT_KEEPALIVES_COUNT = 5
_PRE_PING_MAX_RETRIES = 3


def _parse_pg_database_url(url: str) -> dict[str, Any] | None:
    """解析 postgresql / postgresql+asyncpg / postgresql+psycopg2 URL。"""
    raw = (url or "").strip()
    if not raw:
        return None
    raw = re.sub(r"^postgresql\+\w+://", "postgresql://", raw, count=1, flags=re.IGNORECASE)
    if raw.lower().startswith("postgres://"):
        raw = "postgresql://" + raw[len("postgres://") :]
    parsed = urlparse(raw)
    if parsed.scheme not in ("postgresql", "postgres"):
        return None
    if not parsed.hostname or not parsed.path or parsed.path == "/":
        return None
    return {
        "db_host": parsed.hostname,
        "db_port": int(parsed.port or 5432),
        "db_user": unquote(parsed.username or ""),
        "db_password": unquote(parsed.password or ""),
        "db_name": unquote(parsed.path.lstrip("/").split("?")[0]),
    }


def load_pg_settings() -> dict[str, Any] | None:
    """从 ApplicationConfig 组装 PostgreSQL 连接参数；不足则返回 None。"""
    from config.application_config import get_application_config

    ds = get_application_config().datasource
    direct = (ds.url or "").strip()
    if direct:
        parsed = _parse_pg_database_url(direct)
        if parsed and all(
            parsed.get(k) not in (None, "") for k in ("db_host", "db_user", "db_name")
        ):
            return parsed

    if not all(str(v).strip() for v in (ds.host, ds.port, ds.username, ds.database)):
        return None
    return {
        "db_host": ds.host,
        "db_port": int(ds.port),
        "db_user": ds.username,
        "db_password": ds.password or "",
        "db_name": ds.database,
    }


def is_pg_disconnect_error(exc: BaseException | None) -> bool:
    """判断是否为连接已被服务端/网络掐断类错误。"""
    if exc is None:
        return False
    try:
        from psycopg2 import InterfaceError, OperationalError
    except ImportError:
        InterfaceError = ()  # type: ignore[misc, assignment]
        OperationalError = ()  # type: ignore[misc, assignment]

    if isinstance(exc, (OperationalError, InterfaceError)):
        return True
    msg = str(exc).lower()
    markers = (
        "server closed the connection",
        "connection already closed",
        "connection not open",
        "broken pipe",
        "connection reset",
        "ssl connection has been closed",
        "terminating connection",
        "could not receive data from server",
        "could not send data to server",
    )
    return any(m in msg for m in markers)


class PgDBConfig:
    """PostgreSQL 同步连接池；供 dao 层 SQL 访问。"""

    _connection_pool: Optional[Any] = None
    _pool_lock = threading.RLock()

    def __init__(
        self,
        db_host: str,
        db_port: int,
        db_user: str,
        db_password: str,
        db_name: str,
        *,
        minconn: int = 1,
        maxconn: int = 10,
    ):
        self.db_host = db_host
        self.db_port = db_port
        self.db_user = db_user
        self.db_password = db_password
        self.db_name = db_name
        self.minconn = max(1, int(minconn))
        self.maxconn = max(self.minconn, int(maxconn))
        with PgDBConfig._pool_lock:
            if PgDBConfig._connection_pool is None:
                PgDBConfig._connection_pool = self._create_pool()

    def _connect_kwargs(self) -> dict[str, Any]:
        return {
            "database": self.db_name,
            "user": self.db_user,
            "password": self.db_password,
            "host": self.db_host,
            "port": self.db_port,
            "connect_timeout": _DEFAULT_CONNECT_TIMEOUT,
            "keepalives": 1,
            "keepalives_idle": _DEFAULT_KEEPALIVES_IDLE,
            "keepalives_interval": _DEFAULT_KEEPALIVES_INTERVAL,
            "keepalives_count": _DEFAULT_KEEPALIVES_COUNT,
        }

    def _create_pool(self) -> Any:
        try:
            from psycopg2 import pool
        except ImportError as exc:
            raise RuntimeError(
                "使用 PgDBConfig 需要安装 psycopg2（或 psycopg2-binary）"
            ) from exc
        return pool.SimpleConnectionPool(
            self.minconn,
            self.maxconn,
            **self._connect_kwargs(),
        )

    @classmethod
    def from_config(cls, *, minconn: int = 1, maxconn: int = 10) -> "PgDBConfig":
        settings = load_pg_settings()
        if settings is None:
            raise RuntimeError(
                "PostgreSQL 配置缺失：请在 application.yml 配置 spring.datasource"
            )
        return cls(**settings, minconn=minconn, maxconn=maxconn)

    def _discard_conn(self, conn) -> None:
        pool = PgDBConfig._connection_pool
        if not pool or conn is None:
            return
        try:
            pool.putconn(conn, close=True)
        except Exception:
            try:
                conn.close()
            except Exception:
                pass

    def _pre_ping(self, conn) -> bool:
        """返回 True 表示连接可用。"""
        if conn is None or getattr(conn, "closed", 1):
            return False
        cur = None
        try:
            cur = conn.cursor()
            cur.execute("SELECT 1")
            cur.fetchone()
            return True
        except Exception as exc:
            logger.debug("PostgreSQL pre-ping 失败: %s", exc)
            try:
                conn.rollback()
            except Exception:
                pass
            return False
        finally:
            if cur is not None:
                try:
                    cur.close()
                except Exception:
                    pass

    def _get_connection(self):
        """取连接并 pre-ping；坏连接丢弃后重试。"""
        last_exc: BaseException | None = None
        for _ in range(_PRE_PING_MAX_RETRIES):
            with PgDBConfig._pool_lock:
                pool = PgDBConfig._connection_pool
                if not pool:
                    raise RuntimeError("PostgreSQL 连接池未初始化")
                conn = pool.getconn()
            if self._pre_ping(conn):
                return conn
            self._discard_conn(conn)
            last_exc = RuntimeError("pre-ping failed")
        if last_exc:
            raise RuntimeError(
                f"PostgreSQL 连接池无可用连接（pre-ping 重试 {_PRE_PING_MAX_RETRIES} 次失败）"
            ) from last_exc
        raise RuntimeError("PostgreSQL 连接池无可用连接")

    def release_conn(self, conn, *, close: bool = False) -> None:
        pool = PgDBConfig._connection_pool
        if not pool or conn is None:
            return
        try:
            if close or getattr(conn, "closed", 0):
                pool.putconn(conn, close=True)
            else:
                pool.putconn(conn)
        except Exception:
            try:
                pool.putconn(conn, close=True)
            except Exception:
                try:
                    conn.close()
                except Exception:
                    pass

    def close_all_pool(self) -> None:
        with PgDBConfig._pool_lock:
            if PgDBConfig._connection_pool:
                try:
                    PgDBConfig._connection_pool.closeall()
                finally:
                    PgDBConfig._connection_pool = None

    def recreate_pool(self) -> None:
        """关闭并重建连接池（health / 断连自愈）。"""
        with PgDBConfig._pool_lock:
            if PgDBConfig._connection_pool:
                try:
                    PgDBConfig._connection_pool.closeall()
                except Exception as exc:
                    logger.warning("关闭旧 PostgreSQL 连接池失败: %s", exc)
                finally:
                    PgDBConfig._connection_pool = None
            PgDBConfig._connection_pool = self._create_pool()
            logger.info(
                "PostgreSQL 连接池已重建 host=%s port=%s db=%s",
                self.db_host,
                self.db_port,
                self.db_name,
            )

    def ping(self, *, recreate_on_failure: bool = False) -> bool:
        """快速探活；失败时可重建池再试一次。"""
        try:
            self.query_one("SELECT 1")
            return True
        except Exception as exc:
            logger.warning("PostgreSQL ping 失败: %s", exc)
            if not recreate_on_failure:
                return False
            try:
                self.recreate_pool()
                self.query_one("SELECT 1")
                return True
            except Exception as exc2:
                logger.error("PostgreSQL ping 重建池后仍失败: %s", exc2)
                return False

    def query_one(self, sql: str, params: tuple | None = None) -> Tuple[Any, ...] | None:
        conn = None
        cursor = None
        broken = False
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(sql, params)
            return cursor.fetchone()
        except Exception as exc:
            broken = is_pg_disconnect_error(exc)
            raise
        finally:
            if cursor:
                try:
                    cursor.close()
                except Exception:
                    pass
            if conn:
                self.release_conn(conn, close=broken)

    def query(self, sql: str, params: tuple | None = None) -> List[Tuple[Any, ...]]:
        conn = None
        cursor = None
        broken = False
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(sql, params)
            return cursor.fetchall()
        except Exception as exc:
            broken = is_pg_disconnect_error(exc)
            raise
        finally:
            if cursor:
                try:
                    cursor.close()
                except Exception:
                    pass
            if conn:
                self.release_conn(conn, close=broken)

    def execute(self, sql: str, params: Tuple = ()) -> int:
        conn = None
        cursor = None
        broken = False
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(sql, params)
            conn.commit()
            return cursor.rowcount
        except Exception as exc:
            broken = is_pg_disconnect_error(exc)
            if conn is not None:
                try:
                    conn.rollback()
                except Exception:
                    broken = True
            raise
        finally:
            if cursor:
                try:
                    cursor.close()
                except Exception:
                    pass
            if conn:
                self.release_conn(conn, close=broken)

    def execute_with_transaction(self, sql: str, params: Tuple = (), conn=None) -> int:
        own_conn = conn is None
        cursor = None
        broken = False
        try:
            if own_conn:
                conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(sql, params)
            rowcount = cursor.rowcount
            if own_conn:
                conn.commit()
            return rowcount
        except Exception as exc:
            broken = is_pg_disconnect_error(exc)
            if own_conn and conn is not None:
                try:
                    conn.rollback()
                except Exception:
                    broken = True
            raise
        finally:
            if cursor:
                try:
                    cursor.close()
                except Exception:
                    pass
            if own_conn and conn is not None:
                self.release_conn(conn, close=broken)

    @contextmanager
    def connection(self):
        """带断连感知的连接上下文（推荐 DAO 使用）。"""
        conn = self._get_connection()
        broken = False
        try:
            yield conn
        except Exception as exc:
            broken = is_pg_disconnect_error(exc)
            raise
        finally:
            self.release_conn(conn, close=broken)

    @contextmanager
    def transaction(self):
        conn = self._get_connection()
        broken = False
        try:
            yield conn
            conn.commit()
        except Exception as exc:
            broken = is_pg_disconnect_error(exc)
            try:
                conn.rollback()
            except Exception:
                broken = True
            raise
        finally:
            self.release_conn(conn, close=broken)
