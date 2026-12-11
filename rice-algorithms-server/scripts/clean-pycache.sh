#!/usr/bin/env bash
# 清理本仓库内全部 __pycache__ / *.pyc（已在 .gitignore）
# Python 下次 import 时自动重建，无需手工重建。
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

removed_dirs=0
while IFS= read -r -d '' d; do
  case "$d" in
    */.venv/*) continue ;;
  esac
  rm -rf "$d"
  removed_dirs=$((removed_dirs + 1))
done < <(find "$ROOT" -type d -name '__pycache__' -print0 2>/dev/null || true)

removed_pyc=0
while IFS= read -r -d '' f; do
  case "$f" in
    */.venv/*) continue ;;
  esac
  rm -f "$f"
  removed_pyc=$((removed_pyc + 1))
done < <(find "$ROOT" \( -name '*.pyc' -o -name '*.pyo' \) -type f -print0 2>/dev/null || true)

echo "Removed ${removed_dirs} __pycache__ dir(s), ${removed_pyc} .pyc/.pyo file(s)."
echo "Bytecode will be recreated automatically on next import / uvicorn / pytest."
