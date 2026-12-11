#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-python3}"
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "未找到 python3" >&2
  exit 1
fi

if [[ ! -d .venv ]]; then
  echo "创建虚拟环境 .venv ..."
  "$PYTHON" -m venv .venv
fi

.venv/bin/python -m pip install -U pip
.venv/bin/pip install -r requirements.txt

# 可选：清掉陈旧字节码
bash "$(dirname "$0")/clean-pycache.sh" || true

echo "完成。按需编辑 application.yml，启动: ./scripts/run.sh"
