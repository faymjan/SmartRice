"""TDD：协作取消 registry（platform_task_id → Event）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
for p in (str(ROOT), str(SRC)):
    if p not in sys.path:
        sys.path.insert(0, p)


def test_register_and_request_cancel_sets_event():
    from common.algorithm_cancel_registry import (
        clear,
        is_cancelled,
        register,
        request_cancel,
    )

    clear("pt-1")
    ev = register("pt-1", algorithm_task_id="alg-1")
    assert not ev.is_set()
    assert not is_cancelled("pt-1")
    assert request_cancel("pt-1") is True
    assert ev.is_set()
    assert is_cancelled("pt-1")
    clear("pt-1")


def test_request_cancel_unknown_returns_false():
    from common.algorithm_cancel_registry import clear, request_cancel

    clear("missing-pt")
    assert request_cancel("missing-pt") is False


def test_raise_if_cancelled_raises_algorithm_cancelled():
    from common.algorithm_cancel_registry import (
        AlgorithmCancelled,
        clear,
        raise_if_cancelled,
        register,
        request_cancel,
    )

    clear("pt-raise")
    register("pt-raise")
    request_cancel("pt-raise")
    try:
        raise_if_cancelled("pt-raise")
        assert False, "expected AlgorithmCancelled"
    except AlgorithmCancelled:
        pass
    finally:
        clear("pt-raise")


def test_raise_if_cancelled_noop_when_not_cancelled():
    from common.algorithm_cancel_registry import clear, raise_if_cancelled, register

    clear("pt-ok")
    register("pt-ok")
    raise_if_cancelled("pt-ok")
    raise_if_cancelled(None)
    raise_if_cancelled("")
    clear("pt-ok")
