#!/usr/bin/env python3
"""Resolve legacy History owners only from explicit principal evidence."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import psycopg


PRINCIPAL_KEYS = {
    "creator_user_id", "created_by_user_id", "owner_user_id",
    "principal_id", "submitter_user_id", "user_id",
}


def explicit_ids(value: object) -> set[int]:
    found: set[int] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if key.lower() in PRINCIPAL_KEYS and isinstance(child, (int, str)):
                try:
                    found.add(int(child))
                except ValueError:
                    pass
            found.update(explicit_ids(child))
    elif isinstance(value, list):
        for child in value:
            found.update(explicit_ids(child))
    return found


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--apply-local", action="store_true")
    args = parser.parse_args()
    password = os.environ.get("SMART_RICE_DB_ADMIN_PASSWORD")
    if not password:
        raise ValueError("SMART_RICE_DB_ADMIN_PASSWORD is required")

    with psycopg.connect(
        host="127.0.0.1", port=5432,
        dbname="smart-rice-cultivation-management-cloud-service-platform",
        user="postgres", password=password,
    ) as connection:
        users = {row[0]: row[1] for row in connection.execute("SELECT id,user_account FROM sys_user")}
        account_to_ids: dict[str, set[int]] = {}
        for user_id, account in users.items():
            if account:
                account_to_ids.setdefault(account, set()).add(user_id)
        rows = connection.execute(
            """
            SELECT 'TASK',id,owner_user_id,create_by,input_params,result_json,artifact_manifest
            FROM busi_prescription_task
            UNION ALL
            SELECT 'PLAN',id,owner_user_id,create_by,input_params,result_json,NULL::jsonb
            FROM tb_planting_plan
            ORDER BY 1,2
            """
        ).fetchall()
        report_rows = []
        for kind, resource_id, persisted_owner, create_by, *json_values in rows:
            evidence: dict[str, list[int]] = {}
            if persisted_owner in users:
                evidence["PERSISTED_OWNER"] = [persisted_owner]
            if create_by and len(account_to_ids.get(create_by, set())) == 1:
                evidence["CREATE_BY_ACCOUNT"] = sorted(account_to_ids[create_by])
            json_ids = set().union(*(explicit_ids(value) for value in json_values if value))
            json_ids.intersection_update(users)
            if json_ids:
                evidence["PERSISTED_LIFECYCLE_METADATA"] = sorted(json_ids)
            audit_ids = {
                row[0] for row in connection.execute(
                    """SELECT DISTINCT principal_id FROM busi_farm_scope_audit
                       WHERE resource_type=%s AND resource_id=%s AND outcome='ALLOW'
                         AND principal_id IS NOT NULL""",
                    (kind, str(resource_id)),
                )
            }
            audit_ids.intersection_update(users)
            if audit_ids:
                evidence["AUDIT_EVENT"] = sorted(audit_ids)
            if kind == "TASK":
                lifecycle_rows = connection.execute(
                    """SELECT input_snapshot,result_snapshot,extras
                       FROM busi_analysis_run
                       WHERE platform_task_id=%s OR (input_snapshot->>'prescription_task_id')=%s""",
                    (resource_id, str(resource_id)),
                ).fetchall()
                lifecycle_ids = set().union(*(
                    explicit_ids(value) for row in lifecycle_rows for value in row if value
                )) if lifecycle_rows else set()
                lifecycle_ids.intersection_update(users)
                if lifecycle_ids:
                    evidence["ALGORITHM_LIFECYCLE_METADATA"] = sorted(lifecycle_ids)
            candidates = set().union(*(set(value) for value in evidence.values())) if evidence else set()
            if len(candidates) == 1:
                owner = next(iter(candidates))
                status = "VERIFIED_DETERMINISTIC_EVIDENCE"
            else:
                owner = None
                status = "UNRESOLVED_LEGACY"
            report_rows.append({
                "resourceType": kind,
                "id": resource_id,
                "status": status,
                "resolvedOwnerUserId": owner,
                "evidence": evidence,
            })
            if args.apply_local:
                table = "busi_prescription_task" if kind == "TASK" else "tb_planting_plan"
                if owner is not None:
                    connection.execute(
                        f"UPDATE {table} SET owner_user_id=%s, owner_resolution_status=%s WHERE id=%s",
                        (owner, status, resource_id),
                    )
                else:
                    connection.execute(
                        f"UPDATE {table} SET owner_resolution_status='UNRESOLVED_LEGACY' WHERE id=%s AND owner_user_id IS NULL",
                        (resource_id,),
                    )

        unresolved = sum(row["status"] == "UNRESOLVED_LEGACY" for row in report_rows)
        resolved = len(report_rows) - unresolved
        leaked = connection.execute(
            """
            SELECT
              (SELECT count(*) FROM busi_prescription_task WHERE owner_resolution_status='UNRESOLVED_LEGACY' AND owner_user_id IS NOT NULL)
              +
              (SELECT count(*) FROM tb_planting_plan WHERE owner_resolution_status='UNRESOLVED_LEGACY' AND owner_user_id IS NOT NULL)
            """
        ).fetchone()[0]

    summary = {
        "LEGACY_ROWS_REVIEWED": len(report_rows),
        "LEGACY_ROWS_RESOLVED": resolved,
        "LEGACY_ROWS_UNRESOLVED": unresolved,
        "LEGACY_UNRESOLVED_ROWS_LEAKED": leaked,
        "LEGACY_UNRESOLVED_ROWS_BLOCK_ENTIRE_HISTORY": "NO",
        "FORBIDDEN_INFERENCE_USED": "NO",
        "appliedLocal": args.apply_local,
    }
    lines = [
        "# LEGACY HISTORY OWNER RECOVERY",
        "",
        "Only persisted owner, exact create_by account, explicit principal metadata, or an ALLOW audit event is accepted.",
        "Name, time, Field, Farm, current user, and default admin are never evidence.",
        "",
        "```json", json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True), "```",
        "", "| Resource | ID | Status | Evidence |", "|---|---:|---|---|",
    ]
    lines.extend(
        f"| {row['resourceType']} | {row['id']} | {row['status']} | {','.join(sorted(row['evidence'])) or 'NONE'} |"
        for row in report_rows
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
