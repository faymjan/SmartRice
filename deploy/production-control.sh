#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
COMPOSE_FILE=${SMART_RICE_COMPOSE_FILE:-"$ROOT/docker-compose.production.yml"}
ENV_FILE=${SMART_RICE_PRODUCTION_ENV_FILE:-}
ACTION=${1:-}

case "$ACTION" in start|stop|restart|status|health) ;; *)
  echo "usage: SMART_RICE_PRODUCTION_ENV_FILE=/protected/path/.env.production $0 {start|stop|restart|status|health}" >&2
  exit 64;;
esac

if [ -z "$ENV_FILE" ] || [ ! -f "$ENV_FILE" ]; then
  echo "PRODUCTION_ENV_FILE_GATE=FAIL" >&2
  exit 78
fi

compose() {
  docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE" "$@"
}

case "$ACTION" in
  start)
    compose config --quiet
    compose up -d --remove-orphans
    ;;
  stop)
    # Never remove volumes. Repeated down is intentionally safe.
    compose down --remove-orphans
    ;;
  restart)
    compose config --quiet
    compose up -d --remove-orphans --force-recreate
    ;;
  status)
    compose ps --all
    ;;
  health)
    compose ps --format json | python3 "$ROOT/deploy/production-health.py"
    ;;
esac
