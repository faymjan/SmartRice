#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PUBLIC_KEY_FILE=${SMART_RICE_RSA_PUBLIC_KEY_FILE:-}
TDT_KEY_FILE=${VITE_TDT_ACCESS_KEY_FILE:-}
REGISTRY_PREFIX=${SMART_RICE_RELEASE_REGISTRY_PREFIX:-smart-rice-local}
MINIO_BUCKET_NAME=${VITE_MINIO_BUCKET_NAME:-smart-rice-assets}
TEMP_TDT_FILE=

cleanup() {
  if [ -n "$TEMP_TDT_FILE" ]; then
    rm -f "$TEMP_TDT_FILE"
  fi
}
trap cleanup EXIT

require_digest() {
  value=$1
  name=$2
  if ! printf '%s' "$value" | grep -Eq '^.+@sha256:[0-9a-f]{64}$'; then
    echo "$name must be an immutable image reference pinned by sha256" >&2
    exit 78
  fi
}

for name in WEB_NODE_BUILD_IMAGE WEB_NGINX_RUNTIME_IMAGE SPRING_MAVEN_BUILD_IMAGE SPRING_JRE_RUNTIME_IMAGE ADAPTER_PYTHON_BASE_IMAGE; do
  eval "value=\${$name:-}"
  require_digest "$value" "$name"
done

if [ -z "$PUBLIC_KEY_FILE" ] || [ ! -f "$PUBLIC_KEY_FILE" ]; then
  echo "SMART_RICE_RSA_PUBLIC_KEY_FILE is required" >&2
  exit 78
fi
if [ "$MINIO_BUCKET_NAME" != "smart-rice-assets" ]; then
  echo "VITE_MINIO_BUCKET_NAME must be smart-rice-assets" >&2
  exit 78
fi
if [ -z "$TDT_KEY_FILE" ]; then
  if [ -z "${VITE_TDT_ACCESS_KEY:-}" ]; then
    echo "VITE_TDT_ACCESS_KEY_FILE or VITE_TDT_ACCESS_KEY is required" >&2
    exit 78
  fi
  TEMP_TDT_FILE=$(mktemp)
  chmod 600 "$TEMP_TDT_FILE"
  printf '%s' "$VITE_TDT_ACCESS_KEY" > "$TEMP_TDT_FILE"
  TDT_KEY_FILE=$TEMP_TDT_FILE
fi
if [ ! -f "$TDT_KEY_FILE" ] || [ ! -s "$TDT_KEY_FILE" ]; then
  echo "VITE_TDT_ACCESS_KEY_FILE must name a non-empty file" >&2
  exit 78
fi

commit=$(git -C "$ROOT" rev-parse HEAD)
if ! printf '%s' "$commit" | grep -Eq '^[0-9a-f]{40}$'; then
  echo "Smart Rice source commit is not exact" >&2
  exit 70
fi
if [ -n "$(git -C "$ROOT" status --porcelain)" ]; then
  echo "Release source worktree must be clean" >&2
  exit 70
fi
SOURCE_DATE_EPOCH=$(git -C "$ROOT" log -1 --format=%ct)
export SOURCE_DATE_EPOCH

# OCI provenance attestation embeds a fresh build timestamp even when the
# application layers are identical. Keep the release manifest deterministic;
# Git revision, pinned bases and artifact checksums are recorded separately.
build_options="--pull --provenance=false"

docker build $build_options \
  --build-arg NODE_IMAGE="$WEB_NODE_BUILD_IMAGE" \
  --build-arg NGINX_IMAGE="$WEB_NGINX_RUNTIME_IMAGE" \
  --build-arg SMART_RICE_SOURCE_COMMIT="$commit" \
  --build-arg VITE_MINIO_BUCKET_NAME="$MINIO_BUCKET_NAME" \
  --secret id=smart_rice_rsa_public_key,src="$PUBLIC_KEY_FILE" \
  --secret id=smart_rice_tdt_access_key,src="$TDT_KEY_FILE" \
  -f "$ROOT/web/Dockerfile.production" \
  -t "$REGISTRY_PREFIX/web:$commit" "$ROOT/web"

docker build $build_options \
  --build-arg MAVEN_IMAGE="$SPRING_MAVEN_BUILD_IMAGE" \
  --build-arg JRE_IMAGE="$SPRING_JRE_RUNTIME_IMAGE" \
  --build-arg SMART_RICE_SOURCE_COMMIT="$commit" \
  -f "$ROOT/server/Dockerfile.production" \
  -t "$REGISTRY_PREFIX/spring:$commit" "$ROOT/server"

docker build $build_options \
  --build-arg BASE_IMAGE="$ADAPTER_PYTHON_BASE_IMAGE" \
  --build-arg SMART_RICE_SOURCE_COMMIT="$commit" \
  -f "$ROOT/rice-algorithms-server/Dockerfile" \
  -t "$REGISTRY_PREFIX/adapter:$commit" "$ROOT/rice-algorithms-server"

for image in web spring adapter; do
  docker image inspect "$REGISTRY_PREFIX/$image:$commit" --format '{{.Id}} {{index .Config.Labels "org.opencontainers.image.revision"}}'
done
