#!/usr/bin/env bash
set -Eeuo pipefail

RELEASE_DIR="${1:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
DATA_ROOT="${SMART_RICE_DATA_ROOT:-/srv/smart-rice/data/paddy-condition}"
MANIFEST="$RELEASE_DIR/manifests/ASSET_MANIFEST.json"
[[ -f "$MANIFEST" ]] || { echo "asset manifest missing" >&2; exit 2; }
(cd "$RELEASE_DIR" && sha256sum -c checksums/SHA256SUMS >/dev/null)
python3 - "$MANIFEST" "$DATA_ROOT" <<'PY'
import hashlib, json, os, sys
manifest, root = sys.argv[1:]
records = json.load(open(manifest, encoding="utf-8")).get("files", [])
counts = {"geotiff": 0, "authoritative-jpg": 0, "display-preview": 0}

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

for record in records:
    rel = record["path"]
    if rel.startswith("data/geotiff/"): kind = "geotiff"
    elif rel.startswith("data/authoritative-jpg/"): kind = "authoritative-jpg"
    elif rel.startswith("data/display-preview/"): kind = "display-preview"
    else: continue
    suffix = rel.split(f"data/{kind}/", 1)[1]
    target = os.path.join(root, kind, suffix.replace("/", os.sep))
    if not os.path.isfile(target): raise SystemExit(f"missing production asset: {target}")
    h = sha256_file(target)
    if h != record["sha256"]: raise SystemExit(f"production hash mismatch: {target}")
    counts[kind] += 1
print(json.dumps({"verified": sum(counts.values()), "counts": counts}, ensure_ascii=False))
PY

if command -v mc >/dev/null 2>&1 && [[ -n "${SMART_RICE_MINIO_ALIAS:-}" ]]; then
  bucket="${SMART_RICE_MINIO_ALIAS}/${SMART_RICE_MINIO_BUCKET:-smart-rice-assets}"
  object_count="$(mc ls --recursive "$bucket/paddy-condition/" | wc -l | tr -d ' ')"
  [[ "$object_count" == "32" ]] || { echo "expected 32 paddy image objects, found $object_count" >&2; exit 1; }
  mc anonymous get "$bucket" | grep -qi private
  while IFS= read -r -d '' source; do
    relative="${source#"$RELEASE_DIR/data/object-storage-seed/smart-rice-assets/"}"
    expected="$(sha256sum "$source" | awk '{print $1}')"
    stat_json="$(mc stat --json "$bucket/$relative")"
    python3 - "$expected" "$stat_json" <<'PY'
import json, sys
expected = sys.argv[1]
serialized = json.dumps(json.loads(sys.argv[2]), sort_keys=True).lower()
if expected not in serialized or "immutable" not in serialized or "image/jpeg" not in serialized:
    raise SystemExit("object hash/cache/content-type metadata mismatch")
PY
  done < <(find "$RELEASE_DIR/data/object-storage-seed/smart-rice-assets" -type f -print0)
fi
echo "verify complete"
