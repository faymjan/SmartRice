#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ ! -f src/main.py ]]; then
  echo "缺少 src/main.py，请在 rice-algorithms-server 根目录执行。" >&2
  exit 1
fi

if [[ ! -x .venv/bin/python ]]; then
  echo "未找到 .venv，请先: ./scripts/install.sh" >&2
  exit 1
fi

export ALLOW_LOCAL_TASK_STORE="${ALLOW_LOCAL_TASK_STORE:-1}"
export PYTHONPATH=src
PORT="${RICE_ALGORITHMS_PORT:-18088}"
echo "Rice Algorithms Unified Server -> http://127.0.0.1:${PORT}/system/health"
exec .venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port "$PORT" --workers 1
