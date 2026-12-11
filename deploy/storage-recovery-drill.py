#!/usr/bin/env python3
"""Isolated PostgreSQL, S3 and GeoServer backup/restore drills.

The drill is deliberately fail-closed:

* PostgreSQL restores only to a previously absent database whose name starts
  with ``smart_rice_restore_drill_`` and drops only the database it created.
* S3 restores only to a previously absent bucket whose name starts with
  ``smart-rice-restore-drill-`` and deletes only the bucket it created.
* GeoServer restores only below an empty evidence directory.  It never writes
  to or restarts the source data directory.

Credentials are accepted only through the normal process environment used by
the underlying clients and are never written to evidence or command lines.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import time
import zipfile


DB_DRILL_NAME = re.compile(r"^smart_rice_restore_drill_[0-9]{14}$")
BUCKET_DRILL_NAME = re.compile(r"^smart-rice-restore-drill-[a-z0-9-]{6,48}$")
ROLE_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
SENSITIVE_METADATA = re.compile(r"(?:password|passwd|secret|token|credential|access[-_]?key)", re.I)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def filesystem_path(path: Path) -> Path:
    """Return an absolute path that remains usable beyond MAX_PATH on Windows."""
    resolved = path.resolve()
    if os.name == "nt" and not str(resolved).startswith("\\\\?\\"):
        return Path("\\\\?\\" + str(resolved))
    return resolved


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def new_evidence_dir(path: Path) -> Path:
    resolved = path.resolve()
    if resolved.exists() and any(resolved.iterdir()):
        raise ValueError(f"Evidence directory must be absent or empty: {resolved}")
    resolved.mkdir(parents=True, exist_ok=True)
    return resolved


def require_db_drill_name(name: str) -> None:
    if not DB_DRILL_NAME.fullmatch(name):
        raise ValueError("Restore database must match smart_rice_restore_drill_YYYYMMDDhhmmss")


def require_bucket_drill_name(name: str) -> None:
    if not BUCKET_DRILL_NAME.fullmatch(name):
        raise ValueError("Restore bucket must use the smart-rice-restore-drill- prefix")


def executable(pg_bin_dir: Path | None, name: str) -> str:
    suffix = ".exe" if os.name == "nt" else ""
    if pg_bin_dir:
        candidate = (pg_bin_dir / f"{name}{suffix}").resolve()
        if not candidate.is_file():
            raise FileNotFoundError(f"PostgreSQL executable missing: {candidate}")
        return str(candidate)
    found = shutil.which(name)
    if not found:
        raise FileNotFoundError(f"PostgreSQL executable not found on PATH: {name}")
    return found


def run_checked(args: list[str], *, env: dict[str, str], timeout: int = 1800) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(
            args,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Bounded command timed out after {timeout}s: {Path(args[0]).name}") from exc
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.decode("utf-8", errors="replace")[-2000:].strip()
        raise RuntimeError(f"Command failed: {Path(args[0]).name}: {detail}") from exc


def pg_base_args(args: argparse.Namespace, database: str | None = None) -> list[str]:
    result = ["--host", args.pg_host, "--port", str(args.pg_port), "--username", args.pg_user]
    if database:
        result.extend(["--dbname", database])
    return result


def pg_query(args: argparse.Namespace, database: str, sql: str, env: dict[str, str]) -> bytes:
    command = [executable(args.pg_bin_dir, "psql"), *pg_base_args(args, database), "--no-psqlrc", "--quiet", "--tuples-only", "--no-align", "--set", "ON_ERROR_STOP=1", "--command", sql]
    return run_checked(command, env=env, timeout=120).stdout.replace(b"\r\n", b"\n").strip()


def pg_snapshot(args: argparse.Namespace, database: str, env: dict[str, str]) -> dict[str, object]:
    counts = pg_query(
        args,
        database,
        "SELECT (SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'),"
        "(SELECT count(*) FROM public.tb_soil_field),(SELECT count(*) FROM public.tb_wms_service);",
        env,
    ).decode("ascii").split("|")
    if len(counts) != 3:
        raise RuntimeError("Unexpected PostgreSQL inventory response")
    field_rows = pg_query(args, database, "SELECT to_jsonb(t)::text FROM public.tb_soil_field t ORDER BY t.id;", env)
    wms_rows = pg_query(args, database, "SELECT to_jsonb(t)::text FROM public.tb_wms_service t ORDER BY t.id;", env)
    return {
        "publicTableCount": int(counts[0]),
        "fieldCount": int(counts[1]),
        "wmsCount": int(counts[2]),
        "fieldRowsSha256": hashlib.sha256(field_rows).hexdigest(),
        "wmsRowsSha256": hashlib.sha256(wms_rows).hexdigest(),
    }


def pg_role_snapshot(args: argparse.Namespace, database: str, env: dict[str, str]) -> dict[str, object]:
    if not ROLE_NAME.fullmatch(args.app_role):
        raise ValueError("Application database role has an unsafe identifier")
    role_env = dict(env)
    role_env["PGOPTIONS"] = f"-c app.role={args.app_role}"
    role = pg_query(
        args,
        database,
        "SELECT rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolinherit,rolbypassrls "
        "FROM pg_roles WHERE rolname=current_setting('app.role');",
        role_env,
    ).decode("ascii")
    privileges = pg_query(
        args,
        database,
        "SELECT has_schema_privilege(current_setting('app.role'),'public','USAGE'),"
        "has_schema_privilege(current_setting('app.role'),'public','CREATE'),"
        "has_table_privilege(current_setting('app.role'),'public.tb_soil_field','SELECT'),"
        "has_table_privilege(current_setting('app.role'),'public.tb_soil_field','INSERT'),"
        "has_table_privilege(current_setting('app.role'),'public.tb_soil_field','UPDATE'),"
        "has_table_privilege(current_setting('app.role'),'public.tb_soil_field','DELETE');",
        role_env,
    ).decode("ascii")
    expected_role = "t|f|f|f|f|f"
    expected_privileges = "t|f|t|t|t|t"
    if role != expected_role or privileges != expected_privileges:
        raise RuntimeError("Application role is not least-privilege CRUD ready")
    return {
        "role": args.app_role,
        "login": True,
        "superuser": False,
        "createDatabase": False,
        "createRole": False,
        "inherit": False,
        "bypassRls": False,
        "schemaUsage": True,
        "schemaCreate": False,
        "tableCrud": True,
    }


def pg_apply_runtime_grants(args: argparse.Namespace, database: str, env: dict[str, str]) -> None:
    if not ROLE_NAME.fullmatch(args.app_role):
        raise ValueError("Application database role has an unsafe identifier")
    require_db_drill_name(database)
    # Identifiers are interpolated only after the strict allow-list checks
    # above. Passwords are neither required nor altered during restore.
    sql = f"""
GRANT CONNECT ON DATABASE {database} TO {args.app_role};
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO {args.app_role};
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {args.app_role};
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO {args.app_role};
ALTER DEFAULT PRIVILEGES FOR ROLE {args.pg_user} IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {args.app_role};
ALTER DEFAULT PRIVILEGES FOR ROLE {args.pg_user} IN SCHEMA public
  GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO {args.app_role};
"""
    pg_query(args, database, sql, env)


def pg_transaction_rollback_gate(args: argparse.Namespace, database: str, env: dict[str, str]) -> None:
    if not ROLE_NAME.fullmatch(args.app_role):
        raise ValueError("Application database role has an unsafe identifier")
    value = pg_query(
        args,
        database,
        f"""
BEGIN;
SET LOCAL ROLE {args.app_role};
CREATE TEMP TABLE smart_rice_rollback_drill(id integer PRIMARY KEY, value text);
INSERT INTO smart_rice_rollback_drill VALUES (1, 'baseline');
SAVEPOINT before_update;
UPDATE smart_rice_rollback_drill SET value='must_rollback' WHERE id=1;
ROLLBACK TO SAVEPOINT before_update;
SELECT value FROM smart_rice_rollback_drill WHERE id=1;
ROLLBACK;
""",
        env,
    ).decode("utf-8")
    if value != "baseline":
        raise RuntimeError("Application-role transaction rollback gate failed")


def run_postgres_drill(args: argparse.Namespace) -> dict[str, object]:
    require_db_drill_name(args.restore_database)
    if args.source_database == args.restore_database:
        raise ValueError("Source and restore database must differ")
    evidence = new_evidence_dir(args.evidence_dir)
    dump_path = evidence / "business.dump"
    env = dict(os.environ)
    env["PGCLIENTENCODING"] = "UTF8"
    started = time.monotonic()
    created = False
    target_exists = pg_query(
        args,
        "postgres",
        "SELECT count(*) FROM pg_database WHERE datname = current_setting('app.restore_database');",
        {**env, "PGOPTIONS": f"-c app.restore_database={args.restore_database}"},
    )
    if target_exists != b"0":
        raise RuntimeError("Restore database already exists; nothing was changed")
    source = pg_snapshot(args, args.source_database, env)
    source_role = pg_role_snapshot(args, args.source_database, env)
    try:
        run_checked(
            [
                executable(args.pg_bin_dir, "pg_dump"),
                *pg_base_args(args, args.source_database),
                "--format=custom",
                "--no-owner",
                "--no-acl",
                "--file",
                str(dump_path),
            ],
            env=env,
        )
        run_checked(
            [executable(args.pg_bin_dir, "createdb"), *pg_base_args(args), args.restore_database],
            env=env,
            timeout=120,
        )
        created = True
        run_checked(
            [
                executable(args.pg_bin_dir, "pg_restore"),
                *pg_base_args(args, args.restore_database),
                "--no-owner",
                "--no-acl",
                "--exit-on-error",
                str(dump_path),
            ],
            env=env,
        )
        restored = pg_snapshot(args, args.restore_database, env)
        if source != restored:
            raise RuntimeError("Restored PostgreSQL inventory/fingerprints differ from source")
        pg_apply_runtime_grants(args, args.restore_database, env)
        restored_role = pg_role_snapshot(args, args.restore_database, env)
        if source_role != restored_role:
            raise RuntimeError("Restored PostgreSQL application-role contract differs from source")
        pg_transaction_rollback_gate(args, args.restore_database, env)
        result = {
            "gate": "PASS",
            "startedAt": utc_now(),
            "durationSeconds": round(time.monotonic() - started, 3),
            "sourceDatabase": args.source_database,
            "restoreDatabase": args.restore_database,
            "dumpBytes": dump_path.stat().st_size,
            "dumpSha256": sha256_file(dump_path),
            "source": source,
            "restored": restored,
            "sourceApplicationRole": source_role,
            "restoredApplicationRole": restored_role,
            "restoreGrantBootstrap": "PASS",
            "transactionRollback": "PASS",
            "restoreTargetCreatedByDrill": True,
            "restoreTargetCleanup": "PENDING",
        }
    finally:
        if created:
            run_checked(
                [executable(args.pg_bin_dir, "dropdb"), *pg_base_args(args), "--force", args.restore_database],
                env=env,
                timeout=120,
            )
    result["restoreTargetCleanup"] = "PASS"
    write_json(evidence / "postgres-restore-evidence.json", result)
    return result


def safe_metadata(head: dict[str, object]) -> dict[str, object]:
    metadata = dict(head.get("Metadata") or {})
    for key in metadata:
        if SENSITIVE_METADATA.search(str(key)):
            raise RuntimeError("Sensitive object metadata key detected; use an approved encrypted backup path")
    result: dict[str, object] = {"Metadata": metadata}
    mapping = {
        "ContentType": "ContentType",
        "ContentDisposition": "ContentDisposition",
        "ContentEncoding": "ContentEncoding",
        "ContentLanguage": "ContentLanguage",
        "CacheControl": "CacheControl",
    }
    for source, target in mapping.items():
        if head.get(source) is not None:
            result[target] = head[source]
    return result


def delete_bucket_created_by_drill(client: object, bucket: str) -> None:
    require_bucket_drill_name(bucket)
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket):
        # RustFS requires Content-MD5 for DeleteObjects while some botocore
        # releases do not add it.  Individual deletes are slower but bounded,
        # portable, and make cleanup reliable for this small isolated bucket.
        for item in page.get("Contents", []):
            client.delete_object(Bucket=bucket, Key=item["Key"])
    client.delete_bucket(Bucket=bucket)


def stream_sha256(body: object, destination: Path | None = None) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    stream = destination.open("wb") if destination else None
    try:
        while True:
            chunk = body.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
            size += len(chunk)
            if stream:
                stream.write(chunk)
    finally:
        body.close()
        if stream:
            stream.close()
    return digest.hexdigest(), size


def run_s3_drill(args: argparse.Namespace) -> dict[str, object]:
    require_bucket_drill_name(args.restore_bucket)
    if args.source_bucket == args.restore_bucket:
        raise ValueError("Source and restore bucket must differ")
    evidence = new_evidence_dir(args.evidence_dir)
    blobs = evidence / "objects"
    blobs.mkdir()
    try:
        import boto3
        from botocore.config import Config
        from botocore.exceptions import ClientError
    except ImportError as exc:
        raise RuntimeError("boto3/botocore are required for the S3 recovery drill") from exc
    client = boto3.client(
        "s3",
        endpoint_url=args.s3_endpoint,
        region_name=args.s3_region,
        config=Config(connect_timeout=5, read_timeout=60, retries={"max_attempts": 3, "mode": "standard"}),
    )
    try:
        client.head_bucket(Bucket=args.restore_bucket)
    except ClientError as exc:
        if int(exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0)) not in (403, 404):
            raise
    else:
        raise RuntimeError("Restore bucket already exists; nothing was changed")
    started = time.monotonic()
    entries: list[dict[str, object]] = []
    created = False
    try:
        client.create_bucket(Bucket=args.restore_bucket)
        created = True
        for page in client.get_paginator("list_objects_v2").paginate(Bucket=args.source_bucket):
            for item in page.get("Contents", []):
                key = str(item["Key"])
                head = client.head_object(Bucket=args.source_bucket, Key=key)
                metadata = safe_metadata(head)
                response = client.get_object(Bucket=args.source_bucket, Key=key)
                blob_name = hashlib.sha256(key.encode("utf-8")).hexdigest()
                blob_path = blobs / blob_name
                digest, size = stream_sha256(response["Body"], blob_path)
                if size != int(item["Size"]):
                    raise RuntimeError("Object size changed during backup")
                client.upload_file(str(blob_path), args.restore_bucket, key, ExtraArgs=metadata)
                restored = client.get_object(Bucket=args.restore_bucket, Key=key)
                restored_digest, restored_size = stream_sha256(restored["Body"])
                if (restored_digest, restored_size) != (digest, size):
                    raise RuntimeError("Restored object checksum/size mismatch")
                entries.append({
                    "key": key,
                    "blob": blob_name,
                    "bytes": size,
                    "sha256": digest,
                    "metadata": metadata,
                })
        entries.sort(key=lambda entry: str(entry["key"]))
        result = {
            "gate": "PASS",
            "startedAt": utc_now(),
            "durationSeconds": round(time.monotonic() - started, 3),
            "endpoint": args.s3_endpoint,
            "sourceBucket": args.source_bucket,
            "restoreBucket": args.restore_bucket,
            "objectCount": len(entries),
            "objectBytes": sum(int(entry["bytes"]) for entry in entries),
            "objects": entries,
            "restoreTargetCreatedByDrill": True,
            "restoreTargetCleanup": "PENDING",
        }
    finally:
        if created:
            delete_bucket_created_by_drill(client, args.restore_bucket)
    result["restoreTargetCleanup"] = "PASS"
    write_json(evidence / "s3-restore-evidence.json", result)
    return result


def tree_manifest(root: Path) -> list[dict[str, object]]:
    root = root.resolve()
    scan_root = filesystem_path(root)
    entries: list[dict[str, object]] = []
    for path in sorted(scan_root.rglob("*")):
        if path.is_symlink():
            raise RuntimeError(f"GeoServer data symlink/junction is not accepted: {path}")
        if not path.is_file():
            continue
        relative = path.relative_to(scan_root).as_posix()
        entries.append({"path": relative, "bytes": path.stat().st_size, "sha256": sha256_file(path)})
    return entries


def extract_zip_safely(archive: Path, destination: Path) -> None:
    root = destination.resolve()
    root.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(archive) as source:
        for item in source.infolist():
            pure = PurePosixPath(item.filename)
            if pure.is_absolute() or ".." in pure.parts or ":" in item.filename or "\\" in item.filename:
                raise RuntimeError(f"Unsafe restore archive entry rejected: {item.filename}")
            target = (root / Path(*pure.parts)).resolve()
            if root not in target.parents and target != root:
                raise RuntimeError(f"Restore archive entry escapes target: {item.filename}")
            # zipfile.extractall still reaches the legacy Windows MAX_PATH
            # boundary on real GeoServer layer names.  Use the Win32 extended
            # path prefix while retaining the same traversal checks above.
            target_io = filesystem_path(target)
            if item.is_dir():
                target_io.mkdir(parents=True, exist_ok=True)
                continue
            target_io.parent.mkdir(parents=True, exist_ok=True)
            with source.open(item, "r") as incoming, target_io.open("wb") as outgoing:
                shutil.copyfileobj(incoming, outgoing, length=1024 * 1024)


def run_geoserver_drill(args: argparse.Namespace) -> dict[str, object]:
    source_dir = args.source_data_dir.resolve()
    if not source_dir.is_dir():
        raise FileNotFoundError(f"GeoServer data directory missing: {source_dir}")
    evidence = new_evidence_dir(args.evidence_dir)
    archive = evidence / "geoserver-data.zip"
    restored_dir = evidence / "restored-data"
    started = time.monotonic()
    source_before = tree_manifest(source_dir)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as target:
        for entry in source_before:
            target.write(filesystem_path(source_dir / str(entry["path"])), arcname=str(entry["path"]))
    source_after = tree_manifest(source_dir)
    if source_before != source_after:
        raise RuntimeError("GeoServer data changed during backup; quiesce writes and retry")
    extract_zip_safely(archive, restored_dir)
    restored = tree_manifest(restored_dir)
    if source_before != restored:
        raise RuntimeError("Restored GeoServer tree differs from source")
    result = {
        "gate": "PASS",
        "startedAt": utc_now(),
        "durationSeconds": round(time.monotonic() - started, 3),
        "sourceDataDir": str(source_dir),
        "restoredDataDir": str(restored_dir),
        "fileCount": len(source_before),
        "sourceBytes": sum(int(entry["bytes"]) for entry in source_before),
        "archiveBytes": archive.stat().st_size,
        "archiveSha256": sha256_file(archive),
        "files": source_before,
        "sourceStableDuringBackup": True,
        "restoreTreeIdentity": "PASS",
    }
    write_json(evidence / "geoserver-restore-evidence.json", result)
    return result


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    commands = result.add_subparsers(dest="command", required=True)
    pg = commands.add_parser("postgres")
    pg.add_argument("--pg-bin-dir", type=Path)
    pg.add_argument("--pg-host", default="127.0.0.1")
    pg.add_argument("--pg-port", type=int, default=5432)
    pg.add_argument("--pg-user", required=True)
    pg.add_argument("--source-database", required=True)
    pg.add_argument("--restore-database", required=True)
    pg.add_argument("--app-role", default="smart_rice_app")
    pg.add_argument("--evidence-dir", type=Path, required=True)
    pg.set_defaults(handler=run_postgres_drill)
    s3 = commands.add_parser("s3")
    s3.add_argument("--s3-endpoint", required=True)
    s3.add_argument("--s3-region", default="us-east-1")
    s3.add_argument("--source-bucket", required=True)
    s3.add_argument("--restore-bucket", required=True)
    s3.add_argument("--evidence-dir", type=Path, required=True)
    s3.set_defaults(handler=run_s3_drill)
    geo = commands.add_parser("geoserver")
    geo.add_argument("--source-data-dir", type=Path, required=True)
    geo.add_argument("--evidence-dir", type=Path, required=True)
    geo.set_defaults(handler=run_geoserver_drill)
    return result


def main() -> int:
    args = parser().parse_args()
    result = args.handler(args)
    print(f"{args.command.upper()}_BACKUP_RESTORE_DRILL={result['gate']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
