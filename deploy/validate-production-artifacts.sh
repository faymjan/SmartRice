#!/bin/sh
# Configuration only: never starts Docker, contacts the server or issues TLS.
set -eu
script_dir=$(CDPATH= cd "$(dirname "$0")" && pwd)
exec python3 "$script_dir/validate-production-artifacts.py" "$@"
