"""Path whitelist and output-directory guards (shared; used by satellite)."""
from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import HTTPException

ALLOWED_PATH_BASES: list[str] = []
ALLOWED_BASES: list[str] = []
ALLOWED_OUTPUT_BASES: list[str] = []
_OUTPUT_BASE_STR = ''


def normalize_whitelist(paths: list[str]) -> list[str]:
    cleaned: list[str] = []
    for raw in paths:
        if not raw:
            continue
        abs_p = os.path.normcase(os.path.realpath(os.path.abspath(str(raw))))
        cleaned.append(abs_p)
    return sorted(set(cleaned))


def resolve_user_path(user_path: str) -> str:
    return os.path.realpath(os.path.abspath(os.path.expanduser(user_path)))


def configure_path_guard(
    *,
    base_dir: str,
    output_base_str: str,
    input_base_str: str,
    test_resources_parent: str | Path,
    logger: logging.Logger | None = None,
) -> None:
    global ALLOWED_PATH_BASES, ALLOWED_BASES, ALLOWED_OUTPUT_BASES, _OUTPUT_BASE_STR

    _OUTPUT_BASE_STR = str(output_base_str)

    env_allowed = os.environ.get('ALLOWED_PATH_BASES', '').strip()
    for sep in (';', ','):
        env_allowed = env_allowed.replace(sep, ',')
    env_paths = [p.strip() for p in env_allowed.split(',') if p.strip()]

    if env_paths:
        ALLOWED_PATH_BASES = [os.path.realpath(os.path.abspath(p)) for p in env_paths]
    else:
        parent = os.fspath(test_resources_parent)
        ALLOWED_PATH_BASES = [
            os.path.realpath(os.path.abspath(os.path.join(base_dir, 'resources', 'input'))),
            os.path.realpath(os.path.abspath(os.path.join(base_dir, 'resources', 'outputs'))),
            os.path.realpath(os.path.abspath(os.path.join(parent, 'test', 'satellite', 'resources'))),
        ]

    ALLOWED_BASES = normalize_whitelist(ALLOWED_PATH_BASES)

    env_output = os.environ.get('ALLOWED_OUTPUT_ROOTS', '').strip()
    for sep in (';', ','):
        env_output = env_output.replace(sep, ',')
    env_output_paths = [p.strip() for p in env_output.split(',') if p.strip()]
    if env_output_paths:
        ALLOWED_OUTPUT_BASES = normalize_whitelist(env_output_paths)
    else:
        ALLOWED_OUTPUT_BASES = normalize_whitelist([output_base_str])

    if logger is not None:
        logger.info('当前系统生效的白名单路径有：%s', ALLOWED_PATH_BASES)


def is_path_allowed(user_path: str) -> bool:
    resolved = os.path.normcase(resolve_user_path(user_path))
    for base in ALLOWED_BASES:
        try:
            if os.path.commonpath([base, resolved]) == base:
                return True
        except ValueError:
            continue
    return False


def is_output_root_allowed(user_path: str) -> bool:
    resolved = os.path.normcase(resolve_user_path(user_path))
    for base in ALLOWED_OUTPUT_BASES:
        try:
            if os.path.commonpath([base, resolved]) == base:
                return True
        except ValueError:
            continue
    return False


def ensure_task_output_dir(task_basename: str) -> str:
    if not task_basename:
        raise HTTPException(status_code=400, detail='task_basename 不能为空')
    if any(sep in task_basename for sep in ('..', '/', '\\', ':')):
        raise HTTPException(status_code=400, detail='task_basename 非法')
    candidate = os.path.realpath(os.path.join(_OUTPUT_BASE_STR, task_basename))
    base_real = os.path.realpath(_OUTPUT_BASE_STR)
    try:
        if os.path.commonpath([base_real, candidate]) != base_real:
            raise HTTPException(status_code=403, detail='路径越界')
    except ValueError:
        raise HTTPException(status_code=403, detail='路径越界')
    if not os.path.isdir(candidate):
        raise HTTPException(status_code=404, detail=f'输出目录不存在: {task_basename}')
    return candidate
