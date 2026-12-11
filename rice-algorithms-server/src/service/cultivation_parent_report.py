"""Render one user-visible cultivation report for one parent planting plan.

This module is deliberately presentation-only.  It receives already-computed
per-field canonical results and never derives or changes scientific values.
"""
from __future__ import annotations

from datetime import datetime, timezone
from html import escape
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from service.cultivation_report_pdf import _register_pdf_font

PARENT_REPORT_SCHEMA = "CULTIVATION_PARENT_REPORT_V1"


def _text(value: Any, default: str = "-") -> str:
    if value is None or value == "":
        return default
    return escape(str(value))


def _value(root: Any, *path: str) -> Any:
    current = root
    for key in path:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _rows(mapping: dict[str, Any], keys: list[tuple[str, str]]) -> list[list[str]]:
    rows: list[list[str]] = []
    for key, label in keys:
        value = mapping.get(key)
        if value is not None and value != "":
            rows.append([label, str(value)])
    return rows


def _table(rows: list[list[Any]], font_name: str, widths: list[float] | None = None) -> Table:
    table = Table(rows, colWidths=widths, repeatRows=1 if rows else 0, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#243746")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#A9BAC6")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF3F8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def _validate(payload: dict[str, Any]) -> list[dict[str, Any]]:
    if payload.get("schema") != PARENT_REPORT_SCHEMA:
        raise ValueError("invalid parent cultivation report schema")
    fields = payload.get("fields")
    if not isinstance(fields, list) or not fields:
        raise ValueError("parent cultivation report requires fields")
    identities: set[str] = set()
    for field in fields:
        if not isinstance(field, dict) or field.get("status") != "SUCCESS":
            raise ValueError("all parent report fields must be successful")
        field_id = str(field.get("fieldId") or "").strip()
        if not field_id or field_id in identities:
            raise ValueError("field identity is missing or duplicated")
        identities.add(field_id)
        identity = field.get("canonicalExecution")
        if not isinstance(identity, dict) or not identity.get("source_commit") or not identity.get("contract_fingerprint"):
            raise ValueError("canonical provenance is missing")
    return fields


def render_parent_report(payload: dict[str, Any]) -> bytes:
    """Return one PDF containing every field in deterministic payload order."""
    fields = _validate(payload)
    parent = payload.get("parent") if isinstance(payload.get("parent"), dict) else {}
    font_name = _register_pdf_font()
    styles = getSampleStyleSheet()
    title = ParagraphStyle(
        "ParentTitle", parent=styles["Title"], fontName=font_name, fontSize=18,
        leading=24, alignment=TA_CENTER, textColor=colors.HexColor("#174A63"), spaceAfter=10,
    )
    heading = ParagraphStyle(
        "ParentHeading", parent=styles["Heading2"], fontName=font_name, fontSize=12,
        leading=16, textColor=colors.HexColor("#176B87"), spaceBefore=8, spaceAfter=6,
    )
    body = ParagraphStyle(
        "ParentBody", parent=styles["BodyText"], fontName=font_name, fontSize=8.5,
        leading=13, textColor=colors.HexColor("#243746"),
    )
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=A4, rightMargin=16 * mm, leftMargin=16 * mm,
        topMargin=14 * mm, bottomMargin=14 * mm,
        title=f"播栽方案 {parent.get('id', '')}", author="Smart Rice",
    )
    story: list[Any] = [Paragraph("智慧稻作播栽方案", title)]
    generated_at = parent.get("generatedAt") or datetime.now(timezone.utc).isoformat()
    basic = [
        ["父处方编号", _text(parent.get("id"))],
        ["方案名称", _text(parent.get("planName"))],
        ["农场", _text(parent.get("farmName") or parent.get("farmId"))],
        ["季节", _text(parent.get("season"))],
        ["田块数量", str(len(fields))],
        ["生成时间", _text(generated_at)],
    ]
    story.extend([Paragraph("基本信息", heading), _table(basic, font_name, [36 * mm, 126 * mm])])
    story.extend(
        [
            Paragraph("总体摘要", heading),
            Paragraph(
                f"本次处方覆盖 {_text(len(fields))} 个田块。所有田块均通过批量前置校验，并完成独立 Canonical 计算后汇聚为本报告。",
                body,
            ),
            Spacer(1, 4 * mm),
        ]
    )

    for index, field in enumerate(fields, start=1):
        if index > 1:
            story.append(PageBreak())
        name = field.get("fieldName") or f"田块 {field.get('fieldId')}"
        story.append(Paragraph(f"田块 {index}：{_text(name)}", heading))
        identity = field.get("canonicalExecution") or {}
        soil = field.get("soilEligibility") if isinstance(field.get("soilEligibility"), dict) else {}
        field_rows = [
            ["田块 ID", _text(field.get("fieldId"))],
            ["田块名称", _text(name)],
            ["Child Task ID", _text(field.get("taskId"))],
            ["结构化结果 ID", _text(field.get("reportId"))],
            ["采样绑定状态", _text(soil.get("status"))],
            ["完成时间", _text(field.get("completedAt"))],
        ]
        story.append(_table(field_rows, font_name, [36 * mm, 126 * mm]))

        variables = soil.get("variables") if isinstance(soil.get("variables"), dict) else {}
        soil_rows: list[list[Any]] = [["指标", "值", "单位", "来源样本", "状态"]]
        for variable, detail in variables.items():
            detail = detail if isinstance(detail, dict) else {}
            soil_rows.append(
                [
                    _text(variable), _text(detail.get("value")), _text(detail.get("unit")),
                    _text(detail.get("sourceTestId")), _text(detail.get("status")),
                ]
            )
        if len(soil_rows) > 1:
            story.extend([Paragraph("受治理土壤输入", heading), _table(soil_rows, font_name)])

        summary = field.get("resultSummary") if isinstance(field.get("resultSummary"), dict) else {}
        summary_rows = _rows(
            summary,
            [
                ("plantingVariety", "品种"), ("targetYield", "目标产量"),
                ("actualSowingDate", "播种日期"), ("actualTransplantDate", "移栽日期"),
            ],
        )
        if summary_rows:
            story.extend([Paragraph("计算结果摘要", heading), _table(summary_rows, font_name, [36 * mm, 126 * mm])])
        story.extend(
            [
                Paragraph("可追溯来源", heading),
                _table(
                    [
                        ["Canonical source commit", _text(identity.get("source_commit"))],
                        ["Contract fingerprint", _text(identity.get("contract_fingerprint"))],
                    ],
                    font_name,
                    [44 * mm, 118 * mm],
                ),
            ]
        )

    story.extend(
        [
            PageBreak(),
            Paragraph("科学边界与含水量语义", heading),
            Paragraph(
                "本报告仅汇总 Canonical Cultivation 已计算的逐田块结构化结果，不修改算法公式。"
                "moisture_g_per_kg 为可选校验信息；缺失时保持 null，不作为处方执行阻断条件，也不以天气或推测值替代实测值。",
                body,
            ),
        ]
    )
    document.build(story)
    content = buffer.getvalue()
    if not content.startswith(b"%PDF"):
        raise ValueError("parent cultivation report rendering failed")
    return content
