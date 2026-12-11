"""HTTP 业务状态码枚举。"""
from enum import Enum


class HttpStatusEnum(Enum):
    # 2xx
    OK = (200, "成功")
    CREATED = (201, "创建成功")
    ACCEPTED = (202, "已接受")
    NO_CONTENT = (204, "无内容")

    # 4xx
    BAD_REQUEST = (400, "请求参数错误")
    UNAUTHORIZED = (401, "未授权")
    FORBIDDEN = (403, "禁止访问")
    NOT_FOUND = (404, "资源不存在")
    METHOD_NOT_ALLOWED = (405, "请求方法不允许")
    REQUEST_TIMEOUT = (408, "请求超时")
    CONFLICT = (409, "资源冲突")
    PAYLOAD_TOO_LARGE = (413, "请求体过大")
    UNSUPPORTED_MEDIA_TYPE = (415, "不支持的媒体类型")
    UNPROCESSABLE_ENTITY = (422, "请求参数校验失败")
    TOO_MANY_REQUESTS = (429, "请求过于频繁")

    # 5xx
    INTERNAL_SERVER_ERROR = (500, "服务器内部错误")
    NOT_IMPLEMENTED = (501, "接口未实现")
    BAD_GATEWAY = (502, "网关错误")
    SERVICE_UNAVAILABLE = (503, "服务不可用")
    GATEWAY_TIMEOUT = (504, "网关超时")

    def __init__(self, code: int, desc: str):
        self.code = code
        self.desc = desc
