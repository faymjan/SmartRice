#!/usr/bin/env bash
set -Eeuo pipefail

RELEASE_DIR="${1:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
MANIFEST="$RELEASE_DIR/manifests/PRODUCTION_DATASET_MANIFEST.json"
ASSET_MANIFEST="$RELEASE_DIR/manifests/ASSET_MANIFEST.json"
DEST_ROOT="${SMART_RICE_DATA_ROOT:-/srv/smart-rice/data/paddy-condition}"
MINIO_ALIAS="${SMART_RICE_MINIO_ALIAS:-smart-rice}"
MINIO_BUCKET="${SMART_RICE_MINIO_BUCKET:-smart-rice-assets}"

[[ -f "$MANIFEST" && -f "$ASSET_MANIFEST" ]] || { echo "manifest missing" >&2; exit 2; }
(cd "$RELEASE_DIR" && sha256sum -c checksums/SHA256SUMS >/dev/null)

mkdir -p "$DEST_ROOT/geotiff" "$DEST_ROOT/authoritative-jpg" "$DEST_ROOT/display-preview" "$DEST_ROOT/manifests"

# Copy-only: never delete or overwrite an unknown production asset.
python3 - "$RELEASE_DIR" "$DEST_ROOT" <<'PY'
import hashlib, json, os, shutil, sys
release, dest_root = sys.argv[1:]
manifest = json.load(open(os.path.join(release, "manifests/ASSET_MANIFEST.json"), encoding="utf-8"))

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

for record in manifest.get("files", []):
    rel = record["path"]
    if not rel.startswith("data/") or "/object-storage-seed/" in rel:
        continue
    source = os.path.join(release, rel.replace("/", os.sep))
    if not os.path.isfile(source):
        raise SystemExit(f"missing release file: {rel}")
    if sha256_file(source) != record["sha256"]:
        raise SystemExit(f"release hash mismatch: {rel}")
    kind = "geotiff" if rel.startswith("data/geotiff/") else "authoritative-jpg" if rel.startswith("data/authoritative-jpg/") else "display-preview"
    suffix = rel.split(f"data/{kind}/", 1)[1]
    target = os.path.join(dest_root, kind, suffix.replace("/", os.sep))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if os.path.exists(target):
        if sha256_file(target) != record["sha256"]:
            raise SystemExit(f"refusing to overwrite unknown or mismatched production asset: {target}")
    else:
        shutil.copy2(source, target)
PY

cp "$MANIFEST" "$DEST_ROOT/manifests/PRODUCTION_DATASET_MANIFEST.json"
cp "$ASSET_MANIFEST" "$DEST_ROOT/manifests/ASSET_MANIFEST.json"

if command -v mc >/dev/null 2>&1 && mc alias list "$MINIO_ALIAS" >/dev/null 2>&1; then
  mc mb --ignore-existing "$MINIO_ALIAS/$MINIO_BUCKET"
  seed_root="$RELEASE_DIR/data/object-storage-seed/smart-rice-assets"
  while IFS= read -r -d '' source; do
    relative="${source#"$seed_root"/}"
    object="$MINIO_ALIAS/$MINIO_BUCKET/$relative"
    local_md5="$(md5sum "$source" | awk '{print $1}')"
    local_sha256="$(sha256sum "$source" | awk '{print $1}')"
    if remote_json="$(mc stat --json "$object" 2>/dev/null)"; then
      remote_size="$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("size", -1))' <<<"$remote_json")"
      remote_etag="$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("etag", ""))' <<<"$remote_json" | tr -d '"' | tr '[:upper:]' '[:lower:]')"
      [[ "$remote_size" == "$(stat -c '%s' "$source")" ]] || { echo "refusing object size mismatch: $object" >&2; exit 1; }
      [[ "$remote_etag" == "$local_md5" ]] || { echo "refusing object checksum mismatch or multipart ETag: $object" >&2; exit 1; }
    fi
    mc cp --no-color --attr "Cache-Control=private,max-age=31536000,immutable;Content-Type=image/jpeg;X-Amz-Meta-Sha256=$local_sha256" "$source" "$object"
    remote_json="$(mc stat --json "$object")"
    python3 - "$local_sha256" "$remote_json" <<'PY'
import json, sys
expected = sys.argv[1]
payload = json.loads(sys.argv[2])
serialized = json.dumps(payload, sort_keys=True).lower()
if expected not in serialized or "immutable" not in serialized or "image/jpeg" not in serialized:
    raise SystemExit("object metadata verification failed")
PY
  done < <(find "$seed_root" -type f -print0)
  mc anonymous get "$MINIO_ALIAS/$MINIO_BUCKET" | grep -qi private
else
  echo "MinIO import skipped: configure mc alias '$MINIO_ALIAS' before object-storage import" >&2
fi
echo "bootstrap complete: $DEST_ROOT"
