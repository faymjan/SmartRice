"""从完整 plan 提取 Spring 对齐的业务摘要（阶段 0-R）。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _pick_first(*values: Any) -> Any:
    for val in values:
        if val is None:
            continue
        if isinstance(val, str) and not val.strip():
            continue
        return val
    return None


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def build_plan_result_summary(plan: dict[str, Any] | None, *, report_id: str | None = None) -> dict[str, Any]:
    """构建与 Spring ``buildResultSummary`` 对齐的扁平摘要。"""
    root = plan if isinstance(plan, dict) else {}
    oi = _as_dict(root.get("original_input"))
    summary_blk = _as_dict(root.get("summary"))
    tables = _as_dict(root.get("tables"))
    recs = _as_dict(root.get("recommendations"))
    computed = _as_dict(root.get("computed"))
    v2 = _as_dict(computed.get("frontend_report_v2"))
    v2_basic = _as_dict(v2.get("basic"))
    v2_dates = _as_dict(v2.get("dates"))
    v2_meta = _as_dict(v2.get("meta"))
    v2_yield = _as_dict(v2.get("yield"))
    v2_water = _as_dict(v2.get("water"))

    planting_variety = _pick_first(
        root.get("plantingVariety"),
        oi.get("plantingVariety"),
        oi.get("varietyName"),
        oi.get("variety"),
        v2_basic.get("variety"),
        summary_blk.get("栽培品种"),
        root.get("品种名称"),
    )
    target_yield = _pick_first(
        root.get("targetYield"),
        oi.get("targetYield"),
        summary_blk.get("目标产量_kg每亩"),
        v2_basic.get("target_yield_kg_mu"),
        v2_yield.get("target_kg_mu"),
    )
    actual_sowing = _pick_first(
        root.get("actualSowingDate"),
        oi.get("actualSowingDate"),
        oi.get("sowingDate"),
        summary_blk.get("播种期"),
        v2_dates.get("sowing"),
        v2_meta.get("sowing_date"),
    )
    actual_transplant = _pick_first(
        root.get("actualTransplantDate"),
        oi.get("actualTransplantDate"),
        oi.get("transplantDate"),
        summary_blk.get("移栽期"),
        v2_dates.get("transplant"),
        v2_meta.get("transplant_date"),
    )

    growth_stages = _pick_first(
        tables.get("生育进程") if isinstance(tables.get("生育进程"), dict) else None,
        v2.get("stages") if isinstance(v2.get("stages"), dict) else None,
    )

    fertilizer_plan: dict[str, Any] | None = None
    fert_rec = recs.get("fertilizer_plan")
    if isinstance(fert_rec, dict) and fert_rec:
        fertilizer_plan = fert_rec
    else:
        fert_tbl = tables.get("肥料施用")
        if isinstance(fert_tbl, dict) and fert_tbl:
            totals = {
                k: fert_tbl[k]
                for k in (
                    "施用量_N_kg每公顷",
                    "施用量_P2O5_kg每公顷",
                    "施用量_K2O_kg每公顷",
                    "totals_kg_mu",
                )
                if fert_tbl.get(k) is not None
            }
            phase_split = fert_tbl.get("阶段拆分")
            if totals or isinstance(phase_split, dict):
                fertilizer_plan = {"totals": totals or None, "phase_split": phase_split}

    water_management: dict[str, Any] | None = None
    if isinstance(root.get("water_management"), dict) and root["water_management"]:
        water_management = root["water_management"]
    elif isinstance(tables.get("水分管理"), dict) and tables["水分管理"]:
        water_management = tables["水分管理"]
    elif isinstance(summary_blk.get("灌溉需水_mm"), (int, float)):
        water_management = {"total_irrigation_mm": summary_blk["灌溉需水_mm"]}
    elif v2_water:
        water_management = dict(v2_water)

    out: dict[str, Any] = {}
    if report_id:
        out["reportId"] = report_id
    if planting_variety is not None:
        out["plantingVariety"] = planting_variety
    if target_yield is not None:
        out["targetYield"] = target_yield
    if actual_sowing is not None:
        out["actualSowingDate"] = actual_sowing
    if actual_transplant is not None:
        out["actualTransplantDate"] = actual_transplant
    if growth_stages is not None:
        out["growthStages"] = growth_stages
    if fertilizer_plan is not None:
        out["fertilizerPlan"] = fertilizer_plan
    if water_management is not None:
        out["waterManagement"] = water_management
    return out


def write_plan_summary_file(task_dir: Path, plan: dict[str, Any], *, report_id: str) -> dict[str, Any]:
    """R1：写入 ``summary.json`` 并返回摘要 dict。"""
    summary = build_plan_result_summary(plan, report_id=report_id)
    task_dir.mkdir(parents=True, exist_ok=True)
    (task_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False),
        encoding="utf-8",
    )
    return summary


def read_plan_summary_file(report_dir: Path, *, report_id: str | None = None) -> dict[str, Any] | None:
    summary_path = report_dir / "summary.json"
    if summary_path.is_file():
        try:
            data = json.loads(summary_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    meta_path = report_dir / "result.json"
    if not meta_path.is_file():
        return None
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not isinstance(meta, dict):
        return None
    rid = report_id or meta.get("report_id")
    plan = meta.get("plan")
    if not isinstance(plan, dict):
        return None
    return build_plan_result_summary(plan, report_id=str(rid) if rid else None)
