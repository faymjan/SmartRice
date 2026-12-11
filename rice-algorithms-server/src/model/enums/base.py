"""枚举基类：(code, desc) + from_code / parse_or_default。"""
from __future__ import annotations

from enum import Enum


class CodeDescEnum(Enum):
    def __init__(self, code: str, desc: str):
        self.code = code
        self.desc = desc

    @classmethod
    def codes(cls) -> set[str]:
        return {m.code for m in cls}

    @classmethod
    def from_code(cls, code: str | None):
        if code is None:
            return None
        key = str(code).strip().lower()
        for m in cls:
            if m.code.lower() == key:
                return m
        return None

    @classmethod
    def parse_or_default(cls, code: str | None, default):
        found = cls.from_code(code)
        return found if found is not None else default


def ensure_member(enum_cls: type[CodeDescEnum], code: str, *, label: str) -> CodeDescEnum:
    found = enum_cls.from_code(code)
    if found is None:
        allowed = ", ".join(sorted(enum_cls.codes()))
        raise ValueError(f"未知{label}: {code!r}，允许: {allowed}")
    return found
