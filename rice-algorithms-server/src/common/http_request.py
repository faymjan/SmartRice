"""HTTP 入参公共结构。"""
from dataclasses import dataclass
from typing import Optional


@dataclass
class PageRequest:
    page_no: int = 1
    page_size: int = 10
    order_by: Optional[str] = None
    is_asc: Optional[bool] = True
