"""RGB 输入影像 COG 转换 HTTP 路由（挂载前缀 /rgb，Java 侧调用）。

    POST /rgb/cog/convert        # 触发异步转 COG（body: input_path/output_path）
    GET  /rgb/cog/status/{id}    # 轮询进度与结果（含 bbox/尺寸/CRS 元数据）
"""
from __future__ import annotations

from fastapi import APIRouter, Request

from common.http_response import HttpResponse
from exception import BusinessException
from service import rgb_cog_service as cog_svc

router = APIRouter(prefix="/rgb", tags=["MVP核心接口"])


@router.post("/cog/convert", summary="触发 RGB 输入影像 COG 转换（异步）")
async def convert_cog(request: Request):
    try:
        body = {}
        try:
            body = await request.json()
        except Exception:
            body = {}
        if not isinstance(body, dict):
            body = {}
        input_path = body.get("input_path") or body.get("inputPath")
        output_path = body.get("output_path") or body.get("outputPath")
        if not input_path:
            return HttpResponse.fail(code=400, msg="input_path 不能为空", data=None)
        if not output_path:
            return HttpResponse.fail(code=400, msg="output_path 不能为空", data=None)
        data = cog_svc.convert_cog(input_path=input_path, output_path=output_path)
        return HttpResponse.success(data=data, msg="COG 转换任务已创建")
    except ValueError as exc:
        return HttpResponse.fail(code=400, msg=str(exc), data=None)
    except Exception as exc:
        return HttpResponse.fail(code=500, msg=f"COG 转换提交失败：{exc}", data=None)


@router.get("/cog/status/{cog_task_id}", summary="查询 COG 转换进度与结果")
async def cog_status(cog_task_id: str):
    try:
        data = cog_svc.get_status(cog_task_id)
        return HttpResponse.success(data=data, msg="success")
    except LookupError as exc:
        return HttpResponse.fail(code=404, msg=str(exc), data=None)
    except Exception as exc:
        return HttpResponse.fail(code=500, msg=f"查询失败：{exc}", data=None)
