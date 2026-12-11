"""
统一接口返回体：
  成功 { code, msg, data }
  失败 { code, msg, data }
分页 data 为 PageInfo（total / data / page_no / page_size）。
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from common.http_status_enum import HttpStatusEnum


@dataclass
class PageInfo:
    total: int = 0
    data: Optional[list] = None
    page_no: int = 1
    page_size: int = 10


class HttpResponse:
    @staticmethod
    def success(
        data: Any = None,
        code: int = HttpStatusEnum.OK.code,
        msg: str = HttpStatusEnum.OK.desc,
    ) -> dict[str, Any]:
        return {"code": code, "msg": msg, "data": data}

    @staticmethod
    def fail(
        code: int = HttpStatusEnum.INTERNAL_SERVER_ERROR.code,
        msg: str = HttpStatusEnum.INTERNAL_SERVER_ERROR.desc,
        data: Any = None,
    ) -> dict[str, Any]:
        return {"code": code, "msg": msg, "data": data}

    @staticmethod
    def page_success(
        data: PageInfo | None = None,
        code: int = HttpStatusEnum.OK.code,
        msg: str = HttpStatusEnum.OK.desc,
    ) -> dict[str, Any]:
        return {"code": code, "msg": msg, "data": data}

    @staticmethod
    def page_fail(
        code: int = HttpStatusEnum.INTERNAL_SERVER_ERROR.code,
        msg: str = HttpStatusEnum.INTERNAL_SERVER_ERROR.desc,
    ) -> dict[str, Any]:
        return {"code": code, "msg": msg, "data": PageInfo(data=None, total=0)}
