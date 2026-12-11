"""分页查询入参 DTO（对齐 ``common.http_request.PageRequest``）。

对外 HTTP 仍可用 ``page`` / ``pageSize`` 别名；service 内转换为 page_no / page_size。
响应体若已有 camelCase 列表协议（如 UavRunPageResult），保持兼容，逐步再迁 ``PageInfo``。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from common.http_request import PageRequest


@dataclass
class RunsListQuery(PageRequest):
    """卫星 / UAV runs 列表查询（内部规范字段）。"""

    status: Optional[str] = None
    session_id: Optional[str] = None
    run_type: Optional[str] = None
    created_time_from: Optional[datetime] = None
    created_time_to: Optional[datetime] = None

    @classmethod
    def from_http(
        cls,
        *,
        page: int = 1,
        page_size: int = 20,
        status: str | None = None,
        session_id: str | None = None,
        run_type: str | None = None,
        created_time_from: datetime | None = None,
        created_time_to: datetime | None = None,
        order_by: str | None = None,
        is_asc: bool | None = True,
    ) -> RunsListQuery:
        return cls(
            page_no=max(1, int(page or 1)),
            page_size=max(1, min(100, int(page_size or 20))),
            order_by=order_by,
            is_asc=is_asc,
            status=status,
            session_id=session_id,
            run_type=run_type,
            created_time_from=created_time_from,
            created_time_to=created_time_to,
        )
