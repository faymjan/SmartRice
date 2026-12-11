"""UAV runtime bootstrap: thread env, warnings, import paths."""
from __future__ import annotations

import os
import sys
import warnings
from pathlib import Path

from sklearn.exceptions import InconsistentVersionWarning


def bootstrap_uav_runtime(*, service_dir: Path | None = None) -> None:
    """初始化 UAV 运行环境。``service_dir`` 已废弃，保留参数仅兼容旧调用。"""
    del service_dir
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
    os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")
    warnings.filterwarnings("ignore", category=InconsistentVersionWarning)

    src_root = Path(__file__).resolve().parents[1]
    src_root_str = str(src_root)
    if src_root_str not in sys.path:
        sys.path.insert(0, src_root_str)
