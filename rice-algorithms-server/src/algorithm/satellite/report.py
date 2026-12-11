from __future__ import annotations

import datetime
import os
from typing import Any

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT

from config.satellite_config import BASE_DIR

_BASE_DIR = os.fspath(BASE_DIR)
_FALLBACK_FONT = 'Helvetica'
_FONT_CANDIDATES = [
    ('Project_SimHei', os.path.join(_BASE_DIR, 'resources', 'fonts', 'leminaipao.ttf')),
    ('SourceHanSansCN', os.path.join(_BASE_DIR, 'resources', 'fonts', 'ShanHaiJiGuSongKe-JianFan-2.ttf')),
    ('Win_SimHei', 'C:/Windows/Fonts/simhei.ttf'),
    ('Win_YaHei', 'C:/Windows/Fonts/msyh.ttf'),
    ('Linux_WQY', '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc'),
    ('Linux_Noto', '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'),
]

# busi 白名单专题图文件名（相对 output_dir）
FERTILIZER_THEMATIC_PNG = 'fertilizer_thematic_rgb.png'
CLUSTER_THEMATIC_PNG = 'cluster_thematic_rgb.png'

_REPORT_FONT_IN_USE: str | None = None


def _ensure_report_font() -> str:
    global _REPORT_FONT_IN_USE
    if _REPORT_FONT_IN_USE:
        return _REPORT_FONT_IN_USE
    for font_name, font_path in _FONT_CANDIDATES:
        if not os.path.exists(font_path):
            continue
        try:
            pdfmetrics.registerFont(TTFont(font_name, font_path))
            _REPORT_FONT_IN_USE = font_name
            return _REPORT_FONT_IN_USE
        except Exception:
            continue
    _REPORT_FONT_IN_USE = _FALLBACK_FONT
    return _REPORT_FONT_IN_USE


def _build_styles(font_name: str) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        'Title': ParagraphStyle(
            'ReportTitle', parent=base['Title'], fontName=font_name,
            fontSize=18, leading=24, alignment=TA_CENTER, spaceAfter=12,
        ),
        'Meta': ParagraphStyle(
            'ReportMeta', parent=base['Normal'], fontName=font_name,
            fontSize=10.5, leading=16, firstLineIndent=0, spaceAfter=2,
        ),
        'Section': ParagraphStyle(
            'ReportSection', parent=base['Heading2'], fontName=font_name,
            fontSize=13, leading=18, alignment=TA_LEFT, spaceBefore=8, spaceAfter=6,
        ),
        'Body': ParagraphStyle(
            'ReportBody', parent=base['BodyText'], fontName=font_name,
            fontSize=11, leading=18, firstLineIndent=0, alignment=TA_JUSTIFY, spaceAfter=4,
        ),
        'Caption': ParagraphStyle(
            'ReportCaption', parent=base['Normal'], fontName=font_name,
            fontSize=10, leading=15, alignment=TA_CENTER, spaceBefore=3, spaceAfter=6,
        ),
    }


def _fmt_num(value: Any, precision: int = 2) -> str:
    try:
        return f'{float(value):.{int(precision)}f}'
    except Exception:
        return '--'


def _pick(source: dict[str, Any] | None, *keys: str, default: Any = None) -> Any:
    src = source or {}
    for key in keys:
        if key in src and src[key] not in (None, ''):
            return src[key]
    return default


def _find_thematic_png(output_dir: str, filename: str) -> str | None:
    path = os.path.join(output_dir, filename)
    return path if os.path.isfile(path) else None


def _scaled_image(path: str, max_width_pt: float, max_height_pt: float) -> Image:
    img = Image(path)
    w, h = float(img.imageWidth), float(img.imageHeight)
    if w <= 0 or h <= 0:
        img.drawWidth = max_width_pt
        img.drawHeight = max_height_pt * 0.5
        return img
    scale = min(max_width_pt / w, max_height_pt / h, 1.0)
    img.drawWidth = w * scale
    img.drawHeight = h * scale
    return img


def build_analysis_report_story(
    *,
    result: dict,
    stats: dict,
    output_dir: str,
    styles: dict[str, ParagraphStyle] | None = None,
) -> list[Any]:
    """组装 PDF flowables（供单测与 generate 共用）。"""
    font_name = _ensure_report_font()
    styles = styles or _build_styles(font_name)

    timestamp = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    analysis_id = str(
        _pick(result, 'platform_task_id', 'task_id', 'prescription_task_id')
        or _pick(stats, 'task_id')
        or ''
    ).strip()
    out_dir = os.path.abspath(output_dir)
    if not analysis_id or analysis_id.lower() == 'output':
        parent = os.path.basename(os.path.dirname(out_dir))
        analysis_id = parent if parent and parent.lower() != 'output' else os.path.basename(out_dir)
    crop = str(_pick(stats, 'crop', default='水稻'))
    total_area_ha = _fmt_num(_pick(stats, 'total_area_ha', 'totalAreaHa'))
    if total_area_ha == '--':
        area_mu = _pick(stats, 'total_area_mu', 'totalAreaMu')
        if area_mu is not None:
            try:
                total_area_ha = _fmt_num(float(area_mu) / 15.0)
            except Exception:
                pass
    min_f = _fmt_num(_pick(stats, 'min_f', 'fert_img_min'))
    max_f = _fmt_num(_pick(stats, 'max_f', 'fert_img_max'))
    mean_f = _fmt_num(_pick(stats, 'mean_f', 'fert_img_mean', 'avg_fertilizer_per_ha'))
    if mean_f == '--':
        avg_mu = _pick(stats, 'avg_fertilizer_per_mu')
        if avg_mu is not None:
            try:
                mean_f = _fmt_num(float(avg_mu) * 15.0)
            except Exception:
                pass
    weighted_kg = _fmt_num(_pick(stats, 'total_fertilizer_mass_area_weighted_kg', 'total_fertilizer_kg'))
    mode = str(_pick(result, 'mode', default='quantitative'))

    usable_w = A4[0] - 50 * mm
    usable_h = A4[1] - 60 * mm

    story: list[Any] = []
    story.append(Paragraph('水稻智能施肥处方分析报告', styles['Title']))
    story.append(Paragraph(f'生成时间：{timestamp}', styles['Meta']))
    story.append(Paragraph(f'任务编号：{analysis_id}', styles['Meta']))
    story.append(Paragraph(f'作物类型：{crop}', styles['Meta']))
    story.append(Paragraph(f'输出模式：{mode}', styles['Meta']))
    story.append(Spacer(1, 4 * mm))

    story.append(Paragraph('一、处方统计摘要', styles['Section']))
    story.append(Paragraph(f'总面积：{total_area_ha} ha', styles['Body']))
    story.append(Paragraph(f'处方施肥范围：{min_f} - {max_f} kg/ha', styles['Body']))
    story.append(Paragraph(f'处方平均施肥量：{mean_f} kg/ha', styles['Body']))
    story.append(Paragraph(f'面积加权施肥总量：{weighted_kg} kg', styles['Body']))
    story.append(
        Paragraph(
            '说明：上述统计仅针对田块内有效像元（施肥量≥0），已排除影像 nodata 与田外无效值；'
            '施肥量单位统一为千克每公顷（kg/ha）。',
            styles['Body'],
        )
    )

    fert_png = _find_thematic_png(out_dir, FERTILIZER_THEMATIC_PNG)
    if fert_png:
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph('二、施肥专题图', styles['Section']))
        story.append(
            Paragraph(
                '下图为卫星处方施肥专题图，颜色表示单位面积推荐施肥量（kg/ha）。'
                '暖色（偏红）表示推荐施肥量较高，冷色（偏绿）表示推荐施肥量较低；'
                '田块外无效区域不参与着色与统计。请结合上方统计摘要解读空间差异，'
                '指导分区变量施肥作业。',
                styles['Body'],
            )
        )
        story.append(Spacer(1, 2 * mm))
        story.append(_scaled_image(fert_png, usable_w, usable_h * 0.55))
        story.append(Paragraph('图1 卫星处方施肥专题图（kg/ha）', styles['Caption']))

    cluster_png = _find_thematic_png(out_dir, CLUSTER_THEMATIC_PNG)
    if cluster_png:
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph('三、分区专题图' if fert_png else '二、分区专题图', styles['Section']))
        story.append(
            Paragraph(
                '下图为处方分区专题图，不同颜色代表聚类分区，可用于理解田块内部管理分区结构，'
                '并与施肥量专题图对照使用。',
                styles['Body'],
            )
        )
        story.append(Spacer(1, 2 * mm))
        story.append(_scaled_image(cluster_png, usable_w, usable_h * 0.45))
        story.append(
            Paragraph(
                '图2 卫星处方分区专题图' if fert_png else '图1 卫星处方分区专题图',
                styles['Caption'],
            )
        )

    return story


def generate_analysis_report_from_stats(result: dict, stats: dict, output_dir: str) -> dict[str, str]:
    """Build a lightweight analysis PDF report and return absolute/relative paths."""
    base_dir = os.getcwd()
    out_dir = output_dir or (result.get('output_dir') if isinstance(result, dict) else None) or (stats.get('output_dir') if isinstance(stats, dict) else None)
    if not out_dir:
        raise ValueError('缺少输出目录，无法生成分析报告')

    out_dir = os.path.abspath(out_dir)
    report_dir = os.path.join(out_dir, 'report')
    os.makedirs(report_dir, exist_ok=True)
    pdf_path = os.path.join(report_dir, 'analysis_report_ms.pdf')

    font_name = _ensure_report_font()
    styles = _build_styles(font_name)
    story = build_analysis_report_story(
        result=result if isinstance(result, dict) else {},
        stats=stats if isinstance(stats, dict) else {},
        output_dir=out_dir,
        styles=styles,
    )

    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=A4,
        leftMargin=25 * mm,
        rightMargin=25 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )
    doc.build(story)

    if not os.path.exists(pdf_path):
        raise RuntimeError('PDF 报告生成失败，未找到输出文件')

    try:
        report_rel = os.path.relpath(pdf_path, base_dir).replace('\\', '/')
    except Exception:
        report_rel = os.path.abspath(pdf_path).replace('\\', '/')

    return {'report_path': pdf_path, 'report_rel': report_rel}
