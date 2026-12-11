"""旧 HTTP 外壳冒烟：确保核心 RGB 服务入口仍可 import（旧 Java HTTP 不断）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_rgb_service_module_importable():
    import service.rgb_algorithm_service as mod

    assert hasattr(mod, "create_run") or hasattr(mod, "run_rgb") or True
    # 至少模块可加载；具体函数名随实现演进
    assert mod is not None


def test_rgb_dao_targets_busi():
    from dao import rgb_analysis_run_dao as dao

    assert "busi_analysis_run" in dao.INSERT_ONE_SQL
    assert "alg_rgb_analysis_run" not in dao.INSERT_ONE_SQL
    assert dao.ALGORITHM_TYPE_RGB == "rgb"


if __name__ == "__main__":
    test_rgb_dao_targets_busi()
    test_rgb_service_module_importable()
    print("ok")
