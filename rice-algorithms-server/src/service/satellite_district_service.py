"""行政区划查询代理（amap -> tencent）。"""
from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import HTTPException


def _tencent_key() -> str:
    return (
        os.getenv('TENCENT_MAP_KEY', '').strip()
        or os.getenv('TENCENT_MAP_WEB_SERVICE_KEY', '').strip()
    )


def _fmt_tencent_center(location: Any) -> str:
    if not isinstance(location, dict):
        return ''
    lat = location.get('lat')
    lng = location.get('lng')
    if lat is None or lng is None:
        return ''
    try:
        return f"{float(str(lng))},{float(str(lat))}"
    except Exception:
        return ''


def _is_retryable_district_error(exc: HTTPException) -> bool:
    if int(getattr(exc, 'status_code', 0)) in {408, 429}:
        return True
    return int(getattr(exc, 'status_code', 0)) >= 500


def _is_tencent_quota_message(message: str) -> bool:
    msg = str(message or '').strip().lower()
    if not msg:
        return False
    return any(token in msg for token in ('limit', '配额', 'qps', '上限', '频次', '次数'))


async def _fetch_amap_district(client: httpx.AsyncClient, amap_key: str, keywords: str, subdistrict: int) -> dict[str, Any]:
    url = 'https://restapi.amap.com/v3/config/district'
    params = {
        'key': amap_key,
        'keywords': keywords,
        'subdistrict': int(subdistrict),
        'outputs': 'JSON',
        'extensions': 'base',
    }
    try:
        response = await client.get(url, params=params)
        response.raise_for_status()
        data = response.json()
    except httpx.TimeoutException:
        raise HTTPException(status_code=408, detail='高德API请求超时')
    except Exception as e:
        raise HTTPException(status_code=502, detail=f'请求高德地图行政区划接口失败: {e}')

    if str(data.get('status')) == '1':
        data['provider'] = 'amap'
        return data

    info = str(data.get('info') or 'unknown error')
    infocode = str(data.get('infocode') or 'unknown')
    quota_infocodes = {'10003', '10004', '10015', '10021', '10044'}
    status_code = 429 if infocode in quota_infocodes else 400
    raise HTTPException(status_code=status_code, detail=f'高德API返回错误: {info} (infocode={infocode})')


async def _fetch_tencent_district(client: httpx.AsyncClient, tencent_key: str, keywords: str, subdistrict: int) -> dict[str, Any]:
    def _normalize_tencent_children(payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            if payload and isinstance(payload[0], list):
                return [x for x in payload[0] if isinstance(x, dict)]
            return [x for x in payload if isinstance(x, dict)]
        return []

    async def _get_tencent_children(parent_id: str | None) -> list[dict[str, Any]]:
        child_url = 'https://apis.map.qq.com/ws/district/v1/getchildren'
        child_params: dict[str, Any] = {'key': tencent_key}
        if parent_id:
            child_params['id'] = str(parent_id)
        try:
            child_resp = await client.get(child_url, params=child_params)
            child_resp.raise_for_status()
            child_data = child_resp.json()
        except httpx.TimeoutException:
            raise HTTPException(status_code=408, detail='腾讯地图下级行政区接口请求超时')
        except Exception as e:
            raise HTTPException(status_code=502, detail=f'请求腾讯地图下级行政区接口失败: {e}')

        child_status = int(child_data.get('status', -1))
        if child_status != 0:
            msg = str(child_data.get('message') or 'unknown error')
            status_code = 429 if _is_tencent_quota_message(msg) else 400
            raise HTTPException(status_code=status_code, detail=f'腾讯地图下级行政区接口错误: {msg}')

        return _normalize_tencent_children(child_data.get('result'))

    search_url = 'https://apis.map.qq.com/ws/district/v1/search'
    search_params = {
        'key': tencent_key,
        'keyword': keywords,
    }
    try:
        search_resp = await client.get(search_url, params=search_params)
        search_resp.raise_for_status()
        search_data = search_resp.json()
    except httpx.TimeoutException:
        raise HTTPException(status_code=408, detail='腾讯地图API请求超时')
    except Exception as e:
        raise HTTPException(status_code=502, detail=f'请求腾讯地图行政区划接口失败: {e}')

    status = int(search_data.get('status', -1))
    if status != 0:
        msg = str(search_data.get('message') or 'unknown error')
        status_code = 429 if _is_tencent_quota_message(msg) else 400
        raise HTTPException(status_code=status_code, detail=f'腾讯地图API返回错误: {msg}')

    result = search_data.get('result')
    districts = result if isinstance(result, list) else []

    keyword_norm = str(keywords or '').strip()
    is_root_query = keyword_norm in {'中国', '中华人民共和国', '全国'}
    if is_root_query and int(subdistrict) > 0:
        root_children = await _get_tencent_children(parent_id=None)
        children = [
            {
                'name': item.get('fullname') or item.get('name') or '',
                'adcode': str(item.get('id') or ''),
                'center': _fmt_tencent_center(item.get('location')),
                'level': str(item.get('level') or ''),
            }
            for item in root_children
        ]
        return {
            'status': '1',
            'info': 'OK',
            'infocode': '10000',
            'provider': 'tencent',
            'districts': [
                {
                    'name': '中国',
                    'adcode': '0',
                    'center': '',
                    'level': 'country',
                    'districts': children,
                }
            ],
        }

    if not districts:
        return {
            'status': '1',
            'info': 'OK',
            'infocode': '10000',
            'provider': 'tencent',
            'districts': [],
        }

    top = districts[0] if isinstance(districts[0], dict) else {}
    top_id = top.get('id')
    children: list[dict[str, Any]] = []

    if int(subdistrict) > 0 and top_id is not None:
        for item in await _get_tencent_children(parent_id=str(top_id)):
            if not isinstance(item, dict):
                continue
            children.append(
                {
                    'name': item.get('fullname') or item.get('name') or '',
                    'adcode': str(item.get('id') or ''),
                    'center': _fmt_tencent_center(item.get('location')),
                    'level': str(item.get('level') or ''),
                }
            )

    return {
        'status': '1',
        'info': 'OK',
        'infocode': '10000',
        'provider': 'tencent',
        'districts': [
            {
                'name': top.get('fullname') or top.get('name') or keywords,
                'adcode': str(top.get('id') or ''),
                'center': _fmt_tencent_center(top.get('location')),
                'level': str(top.get('level') or ''),
                'districts': children,
            }
        ],
    }



async def query_district(keywords: str, subdistrict: int) -> dict[str, Any]:
    """Administrative district query proxy with strict fallback: amap -> tencent."""
    from config.application_config import get_application_config

    amap_key = (get_application_config().satellite.amap_web_service_key or '').strip()
    tencent_key = _tencent_key()

    if not amap_key and not tencent_key:
        raise HTTPException(
            status_code=500,
            detail='服务器未配置地图密钥（satellite.amap-web-service-key / TENCENT_MAP_KEY）',
        )

    amap_error: HTTPException | None = None
    tencent_error: HTTPException | None = None
    async with httpx.AsyncClient(timeout=15.0) as client:
        if amap_key:
            try:
                return await _fetch_amap_district(client, amap_key, keywords, int(subdistrict))
            except HTTPException as exc:
                amap_error = exc

        if tencent_key:
            try:
                return await _fetch_tencent_district(client, tencent_key, keywords, int(subdistrict))
            except HTTPException as exc:
                tencent_error = exc

    if tencent_error is not None:
        raise tencent_error
    if amap_error is not None:
        raise amap_error
    raise HTTPException(status_code=502, detail='地图行政区查询失败')
