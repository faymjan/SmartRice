#!/usr/bin/env python3
"""路由禁耦检查：satellite / uav 的 api 路由不得直耦 persistence / lifecycle。

合法测面：
  - api/*

禁止（门面已覆盖路径）：
  - from ...persistence...
  - RunLifecycle / WmsPublish 直 import
  - infra.progress_manager / progress_payload / file_utils / web_assets（路由文件）

用法（仓库根 rice-algorithms-server）::

  python scripts/check_route_coupling.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

ROUTE_GLOBS = [
    "api/**/*.py",
]

# __init__ 注册静态资源允许 web_assets.register_*；其余路由文件禁止
ALLOWED_WEB_ASSETS = re.compile(r"register_(satellite|uav)_web_assets")

FORBIDDEN = [
    (re.compile(r"from\s+[\w.]+\.persistence\b|import\s+[\w.]+\.persistence\b"), "persistence"),
    (re.compile(r"\bRunLifecycle\b"), "RunLifecycle"),
    (re.compile(r"\bWmsPublish\b"), "WmsPublish"),
    (
        re.compile(r"infra\.progress_manager|infra\.progress_payload|infra\.file_utils|infra\.web_assets"),
        "infra direct (use flat *algorithm_service / *runs_service facade)",
    ),
]

# DI 装配文件允许绑 infra；路由处理文件禁止
EXEMPT_INFRA_FILES = frozenset({"deps.py"})


def _iter_route_files() -> list[Path]:
    files: list[Path] = []
    for pattern in ROUTE_GLOBS:
        files.extend(SRC.glob(pattern))
    return sorted({p.resolve() for p in files if p.is_file() and p.name != "__pycache__"})


def main() -> int:
    violations: list[str] = []
    for path in _iter_route_files():
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(ROOT).as_posix()
        for rx, label in FORBIDDEN:
            if not rx.search(text):
                continue
            if label.startswith("infra") and path.name in EXEMPT_INFRA_FILES:
                continue
            if label.startswith("infra") and path.name == "__init__.py" and ALLOWED_WEB_ASSETS.search(text):
                # 仅允许 register_*_web_assets；若同时有 progress_manager 等仍报
                if re.search(r"infra\.(progress_manager|progress_payload|file_utils)", text):
                    violations.append(f"{rel}: {label}")
                continue
            violations.append(f"{rel}: {label}")

    if violations:
        print("ROUTE COUPLING VIOLATIONS:")
        for v in violations:
            print(f"  - {v}")
        return 1
    print("OK: no forbidden coupling in api/http_routes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
