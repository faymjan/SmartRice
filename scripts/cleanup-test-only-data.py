#!/usr/bin/env python3
"""LOCAL_ONLY TEST_ONLY cleanup tool.

Dry-run is the default. Apply requires ``--apply`` and loopback-only dependencies.
Selection is based on explicit ``test_only``/``test_run_id`` metadata plus a small,
versioned legacy allowlist. Unknown or merely date-matched resources are never removed.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import sys
import urllib.parse
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

import asyncpg
import boto3
import redis
import requests
from botocore.config import Config


DB_NAME = "smart-rice-cultivation-management-cloud-service-platform"
DB_HOST = "127.0.0.1"
REDIS_HOST = "127.0.0.1"
MINIO_ENDPOINT = "http://127.0.0.1:19000"
MINIO_BUCKET = "smart-rice-images"
GEOSERVER_BASE = "http://127.0.0.1:8080/geoserver"
CANONICAL_WORKSPACE = "rice_algorithm_server"
LEGACY_FIXTURE = "rice_algorithm_server_TEST_ONLY_phase4c:phase4c_test_only_fixture_001"
RUN_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{5,127}$")


def json_value(value: Any, default: Any) -> Any:
    if value is None:
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def json_safe(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, bytes):
        return f"<bytes:{len(value)}>"
    if isinstance(value, asyncpg.Record):
        return {key: json_safe(value[key]) for key in value.keys()}
    if isinstance(value, dict):
        return {str(key): json_safe(child) for key, child in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(child) for child in value]
    return value


def collect_strings(value: Any, output: set[str]) -> None:
    if isinstance(value, str):
        output.add(value)
    elif isinstance(value, dict):
        for child in value.values():
            collect_strings(child, output)
    elif isinstance(value, list):
        for child in value:
            collect_strings(child, output)


def extract_reference_strings(rows: Iterable[asyncpg.Record]) -> set[str]:
    output: set[str] = set()
    for row in rows:
        for key in row.keys():
            if key in {
                "input_params", "result_json", "result_summary", "artifact_manifest",
                "zip_package", "archive_manifest", "cog_transfer",
            }:
                collect_strings(json_value(row[key], {}), output)
    return output


def ensure_local_only() -> None:
    allowed = ("127.0.0.1", "localhost")
    for value in (DB_HOST, REDIS_HOST, MINIO_ENDPOINT, GEOSERVER_BASE):
        if not any(host in value for host in allowed):
            raise RuntimeError(f"Refusing non-local dependency: {value}")


def selection_sql(alias: str, args: argparse.Namespace, start_index: int = 1) -> tuple[str, list[str]]:
    values: list[str] = []
    clauses = [f"{alias}.test_only = true"]
    if args.run_id:
        values.append(args.run_id)
        clauses.append(f"{alias}.test_run_id = ${start_index}")
    elif args.phase:
        values.append(args.phase)
        clauses.append(
            f"({alias}.test_run_id = ${start_index} OR {alias}.test_run_id LIKE ${start_index} || '-%')"
        )
    return " AND ".join(clauses), values


async def select_db_plan(connection: asyncpg.Connection, args: argparse.Namespace) -> dict[str, Any]:
    task_where, task_values = selection_sql("t", args)
    tasks = await connection.fetch(
        f"""
        SELECT id, task_name, status, algorithm_mode, algorithm_run_id, algorithm_task_id,
               create_time, create_by, remark, test_only, test_run_id, input_params,
               result_json, result_summary, artifact_manifest, zip_package, archive_manifest, cog_transfer
        FROM busi_prescription_task t WHERE {task_where} ORDER BY create_time, id
        """,
        *task_values,
    )
    plan_where, plan_values = selection_sql("p", args)
    plans = await connection.fetch(
        f"""
        SELECT id, plan_name, status, algorithm_task_id, create_time, create_by, remark, test_only, test_run_id
        FROM tb_planting_plan p WHERE {plan_where} ORDER BY create_time, id
        """,
        *plan_values,
    )
    field_where, field_values = selection_sql("f", args)
    fields = await connection.fetch(
        f"""
        SELECT id, name, code, create_time, create_by, remark, test_only, test_run_id
        FROM tb_soil_field f WHERE {field_where} ORDER BY create_time, id
        """,
        *field_values,
    )

    include_legacy = not args.run_id and (not args.phase or args.phase.startswith("legacy-"))
    legacy_runs: list[asyncpg.Record] = []
    if include_legacy and (not args.phase or args.phase in {"legacy-all", "legacy-phase5a"}):
        legacy_runs = list(await connection.fetch(
            """
            SELECT run_id, run_type, status, created_time
            FROM alg_analysis_run t
            WHERE to_jsonb(t)::text ILIKE '%TEST\\_ONLY%' ESCAPE '\\'
            ORDER BY created_time, run_id
            """
        ))

    task_ids = [int(row["id"]) for row in tasks]
    plan_ids = [int(row["id"]) for row in plans]
    field_ids = [int(row["id"]) for row in fields]
    legacy_run_ids = [int(row["run_id"]) for row in legacy_runs]
    algorithm_ids = [str(row["algorithm_task_id"]) for row in tasks + plans if row["algorithm_task_id"]]

    async def count(sql: str, values: list[int]) -> int:
        if not values:
            return 0
        return int(await connection.fetchval(sql, values) or 0)

    busi_run_ids = [int(row["run_id"]) for row in await connection.fetch(
        "SELECT run_id FROM busi_analysis_run WHERE platform_task_id=ANY($1::bigint[])", task_ids
    )] if task_ids else []
    child_counts = {
        "busi_prescription_task_field": await count(
            "SELECT count(*) FROM busi_prescription_task_field WHERE task_id=ANY($1::bigint[])", task_ids),
        "busi_prescription_task_file": await count(
            "SELECT count(*) FROM busi_prescription_task_file WHERE task_id=ANY($1::bigint[])", task_ids),
        "busi_analysis_run": len(busi_run_ids),
        "busi_map_publish": await count(
            "SELECT count(*) FROM busi_map_publish WHERE run_id=ANY($1::bigint[])", busi_run_ids),
        "busi_task_cleanup_job": await count(
            "SELECT count(*) FROM busi_task_cleanup_job WHERE task_id=ANY($1::bigint[])", task_ids),
        "tb_planting_plan_field": await count(
            "SELECT count(*) FROM tb_planting_plan_field WHERE plan_id=ANY($1::bigint[])", plan_ids),
        "tb_soil_field_profile": await count(
            "SELECT count(*) FROM tb_soil_field_profile WHERE field_id=ANY($1::bigint[])", field_ids),
        "tb_soil_field_farming_record": await count(
            "SELECT count(*) FROM tb_soil_field_farming_record WHERE field_id=ANY($1::bigint[])", field_ids),
        "tb_soil_field_metric_history": await count(
            "SELECT count(*) FROM tb_soil_field_metric_history WHERE field_id=ANY($1::bigint[])", field_ids),
        "alg_run_output": await count(
            "SELECT count(*) FROM alg_run_output WHERE run_id=ANY($1::bigint[])", legacy_run_ids),
        "alg_map_publish": await count(
            "SELECT count(*) FROM alg_map_publish WHERE run_id=ANY($1::bigint[])", legacy_run_ids),
    }

    normal_tasks = await connection.fetch(
        """
        SELECT input_params, result_json, result_summary, artifact_manifest,
               zip_package, archive_manifest, cog_transfer
        FROM busi_prescription_task WHERE test_only = false
        """
    )
    return {
        "tasks": tasks,
        "plans": plans,
        "fields": fields,
        "legacy_runs": legacy_runs,
        "task_ids": task_ids,
        "plan_ids": plan_ids,
        "field_ids": field_ids,
        "legacy_run_ids": legacy_run_ids,
        "busi_run_ids": busi_run_ids,
        "algorithm_task_ids": algorithm_ids,
        "child_counts": child_counts,
        "test_reference_strings": extract_reference_strings(tasks),
        "normal_reference_strings": extract_reference_strings(normal_tasks),
    }


def minio_client() -> tuple[Any, str]:
    credentials = (
        ("SMART_RICE", os.environ.get("SMART_RICE_MINIO_ACCESS_KEY"), os.environ.get("SMART_RICE_MINIO_SECRET_KEY")),
        ("RGB_S3", os.environ.get("RGB_S3_ACCESS_KEY"), os.environ.get("RGB_S3_SECRET_KEY")),
        ("LEGACY_SCRIPT", os.environ.get("LEGACY_MINIO_SCRIPT_ACCESS_KEY"), os.environ.get("LEGACY_MINIO_SCRIPT_SECRET_KEY")),
    )
    for source, access, secret in credentials:
        if not access or not secret:
            continue
        client = boto3.client(
            "s3", endpoint_url=MINIO_ENDPOINT, aws_access_key_id=access,
            aws_secret_access_key=secret, region_name="us-east-1",
            config=Config(signature_version="s3v4"),
        )
        try:
            client.head_bucket(Bucket=MINIO_BUCKET)
            return client, source
        except Exception:
            continue
    raise RuntimeError("No existing LOCAL_ONLY MinIO credential can read the canonical bucket")


def list_minio_candidates(client: Any, task_ids: list[int]) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    for task_id in task_ids:
        prefix = f"prescription/{task_id}/"
        continuation: str | None = None
        while True:
            kwargs: dict[str, Any] = {"Bucket": MINIO_BUCKET, "Prefix": prefix, "MaxKeys": 1000}
            if continuation:
                kwargs["ContinuationToken"] = continuation
            page = client.list_objects_v2(**kwargs)
            for item in page.get("Contents", []):
                candidates.append({
                    "key": str(item["Key"]), "size": int(item.get("Size", 0)),
                    "task_id": str(task_id), "reason": "exact TEST_ONLY task-id prefix",
                })
            if not page.get("IsTruncated"):
                break
            continuation = page.get("NextContinuationToken")
    return candidates


def geoserver_layers(password: str) -> list[str]:
    response = requests.get(
        f"{GEOSERVER_BASE}/rest/layers.json", auth=("admin", password), timeout=20,
        headers={"Accept": "application/json"},
    )
    response.raise_for_status()
    return sorted({str(item["name"]) for item in response.json().get("layers", {}).get("layer", [])})


def referenced_layers(all_layers: list[str], references: set[str]) -> set[str]:
    matched: set[str] = set()
    for layer in all_layers:
        short = layer.split(":", 1)[-1]
        qualified = layer if ":" in layer else f"{CANONICAL_WORKSPACE}:{layer}"
        for value in references:
            if layer in value or short in value or qualified in value:
                matched.add(layer)
                break
    return matched


def redis_candidates(task_ids: list[int], algorithm_task_ids: list[str]) -> list[dict[str, Any]]:
    client = redis.Redis(host=REDIS_HOST, port=6379, db=0, decode_responses=True, socket_timeout=5, protocol=2)
    client.ping()
    identifiers = [str(value) for value in task_ids] + algorithm_task_ids
    result = []
    for key in client.scan_iter(match="*", count=500):
        text = str(key)
        if any(identifier and identifier in text for identifier in identifiers):
            result.append({"key": text, "ttl": client.ttl(text), "type": client.type(text)})
    return result


async def snapshot_rows(connection: asyncpg.Connection, plan: dict[str, Any], path: Path) -> None:
    snapshots: dict[str, Any] = {}
    queries = {
        "busi_prescription_task": ("id", plan["task_ids"]),
        "busi_prescription_task_field": ("task_id", plan["task_ids"]),
        "busi_prescription_task_file": ("task_id", plan["task_ids"]),
        "busi_analysis_run": ("platform_task_id", plan["task_ids"]),
        "busi_map_publish": ("run_id", plan["busi_run_ids"]),
        "busi_task_cleanup_job": ("task_id", plan["task_ids"]),
        "tb_planting_plan": ("id", plan["plan_ids"]),
        "tb_planting_plan_field": ("plan_id", plan["plan_ids"]),
        "tb_soil_field": ("id", plan["field_ids"]),
        "tb_soil_field_profile": ("field_id", plan["field_ids"]),
        "tb_soil_field_farming_record": ("field_id", plan["field_ids"]),
        "tb_soil_field_metric_history": ("field_id", plan["field_ids"]),
        "alg_analysis_run": ("run_id", plan["legacy_run_ids"]),
        "alg_run_output": ("run_id", plan["legacy_run_ids"]),
        "alg_map_publish": ("run_id", plan["legacy_run_ids"]),
    }
    for table, (column, values) in queries.items():
        if not values:
            snapshots[table] = []
            continue
        rows = await connection.fetch(
            f'SELECT to_jsonb(t) AS row FROM public."{table}" t WHERE "{column}"=ANY($1::bigint[])', values
        )
        snapshots[table] = [json_safe(row["row"]) for row in rows]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(snapshots, ensure_ascii=False, indent=2), encoding="utf-8")


def delete_geoserver_layer(password: str, name: str) -> None:
    if ":" in name:
        workspace, short = name.split(":", 1)
    else:
        workspace, short = CANONICAL_WORKSPACE, name
    qualified = f"{workspace}:{short}"
    auth = ("admin", password)
    layer_url = f"{GEOSERVER_BASE}/rest/layers/{urllib.parse.quote(qualified, safe='')}"
    layer_response = requests.delete(layer_url, params={"recurse": "true"}, auth=auth, timeout=30)
    if layer_response.status_code not in (200, 202, 204, 404):
        raise RuntimeError(f"GeoServer layer delete failed: {qualified} HTTP {layer_response.status_code}")
    store_url = (
        f"{GEOSERVER_BASE}/rest/workspaces/{urllib.parse.quote(workspace, safe='')}"
        f"/coveragestores/{urllib.parse.quote(short, safe='')}"
    )
    store_response = requests.delete(store_url, params={"recurse": "true", "purge": "metadata"}, auth=auth, timeout=30)
    if store_response.status_code not in (200, 202, 204, 404):
        raise RuntimeError(f"GeoServer store delete failed: {workspace}/{short} HTTP {store_response.status_code}")


async def delete_database(connection: asyncpg.Connection, plan: dict[str, Any]) -> dict[str, int]:
    deleted: dict[str, int] = {}

    async def execute(table: str, column: str, values: list[int]) -> None:
        if not values:
            deleted[table] = 0
            return
        status = await connection.execute(
            f'DELETE FROM public."{table}" WHERE "{column}"=ANY($1::bigint[])', values
        )
        deleted[table] = int(status.split()[-1])

    async with connection.transaction():
        await execute("busi_map_publish", "run_id", plan["busi_run_ids"])
        await execute("busi_analysis_run", "platform_task_id", plan["task_ids"])
        await execute("busi_task_cleanup_job", "task_id", plan["task_ids"])
        await execute("busi_prescription_task_field", "task_id", plan["task_ids"])
        await execute("busi_prescription_task_file", "task_id", plan["task_ids"])
        await execute("busi_prescription_task", "id", plan["task_ids"])
        await execute("tb_planting_plan_field", "plan_id", plan["plan_ids"])
        await execute("tb_planting_plan", "id", plan["plan_ids"])
        await execute("tb_soil_field_metric_history", "field_id", plan["field_ids"])
        await execute("tb_soil_field_farming_record", "field_id", plan["field_ids"])
        await execute("tb_soil_field_profile", "field_id", plan["field_ids"])
        await execute("tb_soil_field", "id", plan["field_ids"])
        await execute("alg_map_publish", "run_id", plan["legacy_run_ids"])
        await execute("alg_run_output", "run_id", plan["legacy_run_ids"])
        await execute("alg_analysis_run", "run_id", plan["legacy_run_ids"])
    return deleted


async def orphan_checks(connection: asyncpg.Connection) -> dict[str, int]:
    checks = {
        "profile_without_field": "SELECT count(*) FROM tb_soil_field_profile p LEFT JOIN tb_soil_field f ON f.id=p.field_id WHERE f.id IS NULL",
        "farming_without_field": "SELECT count(*) FROM tb_soil_field_farming_record r LEFT JOIN tb_soil_field f ON f.id=r.field_id WHERE f.id IS NULL",
        "farming_without_profile": "SELECT count(*) FROM tb_soil_field_farming_record r LEFT JOIN tb_soil_field_profile p ON p.id=r.profile_id WHERE r.profile_id IS NOT NULL AND p.id IS NULL",
        "metric_without_field": "SELECT count(*) FROM tb_soil_field_metric_history m LEFT JOIN tb_soil_field f ON f.id=m.field_id WHERE f.id IS NULL",
        "metric_without_profile": "SELECT count(*) FROM tb_soil_field_metric_history m LEFT JOIN tb_soil_field_profile p ON p.id=m.profile_id WHERE m.profile_id IS NOT NULL AND p.id IS NULL",
        "task_file_without_task": "SELECT count(*) FROM busi_prescription_task_file c LEFT JOIN busi_prescription_task p ON p.id=c.task_id WHERE p.id IS NULL",
        "task_field_without_task": "SELECT count(*) FROM busi_prescription_task_field c LEFT JOIN busi_prescription_task p ON p.id=c.task_id WHERE p.id IS NULL",
        "plan_field_without_plan": "SELECT count(*) FROM tb_planting_plan_field c LEFT JOIN tb_planting_plan p ON p.id=c.plan_id WHERE p.id IS NULL",
    }
    return {name: int(await connection.fetchval(sql) or 0) for name, sql in checks.items()}


async def run(args: argparse.Namespace) -> dict[str, Any]:
    ensure_local_only()
    password = os.environ.pop("SMART_RICE_DB_ADMIN_PASSWORD", "")
    geo_password = os.environ.pop("GEOSERVER_LOCAL_PASSWORD", "")
    if not password or not geo_password:
        raise RuntimeError("LOCAL_ONLY DPAPI-provided database/GeoServer credentials are required")
    connection = await asyncpg.connect(
        host=DB_HOST, port=5432, user="postgres", password=password, database=DB_NAME, timeout=5,
    )
    try:
        plan = await select_db_plan(connection, args)
        s3, credential_source = minio_client()
        all_layers = geoserver_layers(geo_password)
        test_layers = referenced_layers(all_layers, plan["test_reference_strings"])
        normal_layers = referenced_layers(all_layers, plan["normal_reference_strings"])
        if not args.run_id and (not args.phase or args.phase in {"legacy-all", "legacy-phase4c"}):
            if LEGACY_FIXTURE in all_layers:
                test_layers.add(LEGACY_FIXTURE)
        collision = sorted(test_layers & normal_layers)
        if collision:
            raise RuntimeError(f"Refusing layers referenced by normal business data: {collision}")
        minio_objects = list_minio_candidates(s3, plan["task_ids"])
        redis_keys = redis_candidates(plan["task_ids"], plan["algorithm_task_ids"])

        db_resource_count = (
            len(plan["tasks"]) + len(plan["plans"]) + len(plan["fields"]) + len(plan["legacy_runs"])
            + sum(plan["child_counts"].values())
        )
        result: dict[str, Any] = {
            "mode": "apply" if args.apply else "dry-run",
            "scope": args.scope,
            "phase": args.phase,
            "run_id": args.run_id,
            "local_only": True,
            "dependency_order": ["redis", "geoserver", "minio", "database children", "database parents"],
            "selection": {
                "task_ids": [str(value) for value in plan["task_ids"]],
                "task_names": [row["task_name"] for row in plan["tasks"]],
                "plan_ids": [str(value) for value in plan["plan_ids"]],
                "field_ids": [str(value) for value in plan["field_ids"]],
                "legacy_run_ids": [str(value) for value in plan["legacy_run_ids"]],
                "child_counts": plan["child_counts"],
                "geoserver_layers": sorted(test_layers),
                "minio_objects": minio_objects,
                "redis_keys": redis_keys,
            },
            "counts": {
                "database_resources": db_resource_count,
                "tasks": len(plan["tasks"]),
                "plans": len(plan["plans"]),
                "fields": len(plan["fields"]),
                "legacy_runs": len(plan["legacy_runs"]),
                "geoserver_layers": len(test_layers),
                "minio_objects": len(minio_objects),
                "redis_keys": len(redis_keys),
                "safe_delete_total": db_resource_count + len(test_layers) + len(minio_objects) + len(redis_keys),
                "business_layer_collisions": len(collision),
                "unknown_geoserver_orphans_retained": len(set(all_layers) - test_layers - normal_layers),
            },
            "retain_rules": [
                "LOCAL QA accounts are retained",
                "all .runtime audit evidence is retained",
                "normal-business layer references are retained",
                "unknown GeoServer/MinIO orphans are retained",
                "RemoteTIFF is never inspected or modified",
            ],
            "minio_credential_source": credential_source,
            "applied": False,
            "remote_write": False,
        }
        if not args.apply:
            return result

        evidence_dir = Path(args.evidence_dir).resolve() if args.evidence_dir else None
        if evidence_dir:
            await snapshot_rows(connection, plan, evidence_dir / "pre-delete-db-snapshot.json")

        applied: dict[str, Any] = {}
        scopes = {args.scope} if args.scope != "all" else {"db", "redis", "minio", "geoserver"}
        if "redis" in scopes:
            client = redis.Redis(host=REDIS_HOST, port=6379, db=0, decode_responses=True, socket_timeout=5, protocol=2)
            deleted_redis = 0
            for item in redis_keys:
                deleted_redis += int(client.delete(item["key"]))
            applied["redis_keys_deleted"] = deleted_redis
        if "geoserver" in scopes:
            deleted_layers = 0
            for name in sorted(test_layers):
                delete_geoserver_layer(geo_password, name)
                deleted_layers += 1
            remaining = set(geoserver_layers(geo_password))
            if remaining & test_layers:
                raise RuntimeError(f"GeoServer verification failed: {sorted(remaining & test_layers)}")
            applied["geoserver_layers_deleted"] = deleted_layers
        if "minio" in scopes:
            # The local RustFS/MinIO-compatible endpoint requires Content-MD5 for
            # DeleteObjects. Single-key DeleteObject is deterministic and avoids
            # widening the operation beyond the dry-run's exact key allowlist.
            for item in minio_objects:
                s3.delete_object(Bucket=MINIO_BUCKET, Key=item["key"])
            remaining_objects = list_minio_candidates(s3, plan["task_ids"])
            if remaining_objects:
                raise RuntimeError(f"MinIO verification failed for {len(remaining_objects)} objects")
            applied["minio_objects_deleted"] = len(minio_objects)
        if "db" in scopes:
            applied["database_rows_deleted"] = await delete_database(connection, plan)
            applied["orphan_checks"] = await orphan_checks(connection)
            if any(applied["orphan_checks"].values()):
                raise RuntimeError(f"Database orphan verification failed: {applied['orphan_checks']}")

        result["applied"] = True
        result["apply_result"] = applied
        return result
    finally:
        await connection.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Clean explicit LOCAL_ONLY TEST_ONLY data (dry-run by default)")
    parser.add_argument("--apply", action="store_true", help="perform deletion; omitted means dry-run")
    parser.add_argument("--scope", choices=("db", "redis", "minio", "geoserver", "all"), default="all")
    parser.add_argument("--phase", help="select exact test_run_id or its hyphenated descendants")
    parser.add_argument("--run-id", help="select one exact test_run_id")
    parser.add_argument("--evidence-dir", help="ignored runtime directory for apply recovery/evidence")
    parser.add_argument("--output", help="write JSON result to this ignored runtime path")
    args = parser.parse_args()
    if args.phase and args.run_id:
        parser.error("--phase and --run-id are mutually exclusive")
    for value in (args.phase, args.run_id):
        if value and not RUN_ID_RE.fullmatch(value):
            parser.error("phase/run-id must match [a-z0-9][a-z0-9-]{5,127}")
    return args


def main() -> int:
    args = parse_args()
    try:
        payload = asyncio.run(run(args))
        rendered = json.dumps(json_safe(payload), ensure_ascii=False, indent=2)
        if args.output:
            output = Path(args.output).resolve()
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(rendered, encoding="utf-8")
        print(json.dumps({
            "mode": payload["mode"], "scope": payload["scope"], "counts": payload["counts"],
            "applied": payload["applied"], "remote_write": False,
        }, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"error": str(exc), "remote_write": False}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
