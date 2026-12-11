/**
 * HTTP 状态码枚举
 * 根据 IANA 注册的 HTTP 状态码定义
 * 参考: https://www.iana.org/assignments/http-status-codes/http-status-codes.xhtml
 */

/**
 * 信息响应 (1xx)
 */
export enum HttpStatus {
  /**
   * 100 - 继续
   * RFC 9110, 15.2.1
   */
  Continue = 100,

  /**
   * 101 - 切换协议
   * RFC 9110, 15.2.2
   */
  SwitchingProtocols = 101,

  /**
   * 102 - 处理中
   * RFC 2518, 10.1
   */
  Processing = 102,

  /**
   * 103 - 早期提示
   * RFC 8297
   */
  EarlyHints = 103,

  /**
   * 成功响应 (2xx)
   */

  /**
   * 200 - 成功
   * RFC 9110, 15.3.1
   */
  OK = 200,

  /**
   * 201 - 已创建
   * RFC 9110, 15.3.2
   */
  Created = 201,

  /**
   * 202 - 已接受
   * RFC 9110, 15.3.3
   */
  Accepted = 202,

  /**
   * 203 - 非授权信息
   * RFC 9110, 15.3.4
   */
  NonAuthoritativeInfo = 203,

  /**
   * 204 - 无内容
   * RFC 9110, 15.3.5
   */
  NoContent = 204,

  /**
   * 205 - 重置内容
   * RFC 9110, 15.3.6
   */
  ResetContent = 205,

  /**
   * 206 - 部分内容
   * RFC 9110, 15.3.7
   */
  PartialContent = 206,

  /**
   * 207 - 多状态
   * RFC 4918, 11.1
   */
  MultiStatus = 207,

  /**
   * 208 - 已报告
   * RFC 5842, 7.1
   */
  AlreadyReported = 208,

  /**
   * 226 - IM 已使用
   * RFC 3229, 10.4.1
   */
  IMUsed = 226,

  /**
   * 重定向响应 (3xx)
   */

  /**
   * 300 - 多种选择
   * RFC 9110, 15.4.1
   */
  MultipleChoices = 300,

  /**
   * 301 - 永久移动
   * RFC 9110, 15.4.2
   */
  MovedPermanently = 301,

  /**
   * 302 - 临时重定向
   * RFC 9110, 15.4.3
   */
  Found = 302,

  /**
   * 303 - 查看其他位置
   * RFC 9110, 15.4.4
   */
  SeeOther = 303,

  /**
   * 304 - 未修改
   * RFC 9110, 15.4.5
   */
  NotModified = 304,

  /**
   * 305 - 使用代理
   * RFC 9110, 15.4.6
   */
  UseProxy = 305,

  /**
   * 307 - 临时重定向
   * RFC 9110, 15.4.8
   */
  TemporaryRedirect = 307,

  /**
   * 308 - 永久重定向
   * RFC 9110, 15.4.9
   */
  PermanentRedirect = 308,

  /**
   * 客户端错误响应 (4xx)
   */

  /**
   * 400 - 错误请求
   * RFC 9110, 15.5.1
   */
  BadRequest = 400,

  /**
   * 401 - 未授权
   * RFC 9110, 15.5.2
   */
  Unauthorized = 401,

  /**
   * 402 - 需要付款
   * RFC 9110, 15.5.3
   */
  PaymentRequired = 402,

  /**
   * 403 - 禁止访问
   * RFC 9110, 15.5.4
   */
  Forbidden = 403,

  /**
   * 404 - 未找到
   * RFC 9110, 15.5.5
   */
  NotFound = 404,

  /**
   * 405 - 方法不允许
   * RFC 9110, 15.5.6
   */
  MethodNotAllowed = 405,

  /**
   * 406 - 不可接受
   * RFC 9110, 15.5.7
   */
  NotAcceptable = 406,

  /**
   * 407 - 需要代理身份验证
   * RFC 9110, 15.5.8
   */
  ProxyAuthRequired = 407,

  /**
   * 408 - 请求超时
   * RFC 9110, 15.5.9
   */
  RequestTimeout = 408,

  /**
   * 409 - 冲突
   * RFC 9110, 15.5.10
   */
  Conflict = 409,

  /**
   * 410 - 已删除
   * RFC 9110, 15.5.11
   */
  Gone = 410,

  /**
   * 411 - 需要长度
   * RFC 9110, 15.5.12
   */
  LengthRequired = 411,

  /**
   * 412 - 前置条件失败
   * RFC 9110, 15.5.13
   */
  PreconditionFailed = 412,

  /**
   * 413 - 请求实体过大
   * RFC 9110, 15.5.14
   */
  RequestEntityTooLarge = 413,

  /**
   * 414 - 请求 URI 过长
   * RFC 9110, 15.5.15
   */
  RequestURITooLong = 414,

  /**
   * 415 - 不支持的媒体类型
   * RFC 9110, 15.5.16
   */
  UnsupportedMediaType = 415,

  /**
   * 416 - 请求范围不符合要求
   * RFC 9110, 15.5.17
   */
  RequestedRangeNotSatisfiable = 416,

  /**
   * 417 - 期望失败
   * RFC 9110, 15.5.18
   */
  ExpectationFailed = 417,

  /**
   * 418 - 我是茶壶
   * RFC 9110, 15.5.19 (未使用)
   */
  Teapot = 418,

  /**
   * 421 - 请求被误导
   * RFC 9110, 15.5.20
   */
  MisdirectedRequest = 421,

  /**
   * 422 - 无法处理的实体
   * RFC 9110, 15.5.21
   */
  UnprocessableEntity = 422,

  /**
   * 423 - 已锁定
   * RFC 4918, 11.3
   */
  Locked = 423,

  /**
   * 424 - 失败的依赖
   * RFC 4918, 11.4
   */
  FailedDependency = 424,

  /**
   * 425 - 过早
   * RFC 8470, 5.2
   */
  TooEarly = 425,

  /**
   * 426 - 需要升级
   * RFC 9110, 15.5.22
   */
  UpgradeRequired = 426,

  /**
   * 428 - 需要前置条件
   * RFC 6585, 3
   */
  PreconditionRequired = 428,

  /**
   * 429 - 请求过多
   * RFC 6585, 4
   */
  TooManyRequests = 429,

  /**
   * 431 - 请求头字段过大
   * RFC 6585, 5
   */
  RequestHeaderFieldsTooLarge = 431,

  /**
   * 451 - 因法律原因不可用
   * RFC 7725, 3
   */
  UnavailableForLegalReasons = 451,

  /**
   * 服务器错误响应 (5xx)
   */

  /**
   * 500 - 内部服务器错误
   * RFC 9110, 15.6.1
   */
  InternalServerError = 500,

  /**
   * 501 - 未实现
   * RFC 9110, 15.6.2
   */
  NotImplemented = 501,

  /**
   * 502 - 错误网关
   * RFC 9110, 15.6.3
   */
  BadGateway = 502,

  /**
   * 503 - 服务不可用
   * RFC 9110, 15.6.4
   */
  ServiceUnavailable = 503,

  /**
   * 504 - 网关超时
   * RFC 9110, 15.6.5
   */
  GatewayTimeout = 504,

  /**
   * 505 - HTTP 版本不支持
   * RFC 9110, 15.6.6
   */
  HTTPVersionNotSupported = 505,

  /**
   * 506 - 变体也协商
   * RFC 2295, 8.1
   */
  VariantAlsoNegotiates = 506,

  /**
   * 507 - 存储空间不足
   * RFC 4918, 11.5
   */
  InsufficientStorage = 507,

  /**
   * 508 - 检测到循环
   * RFC 5842, 7.2
   */
  LoopDetected = 508,

  /**
   * 510 - 未扩展
   * RFC 2774, 7
   */
  NotExtended = 510,

  /**
   * 511 - 需要网络身份验证
   * RFC 6585, 6
   */
  NetworkAuthenticationRequired = 511,
}

/**
 * 获取 HTTP 状态码对应的文本描述
 * @param code HTTP 状态码
 * @returns 状态码的文本描述，如果未知则返回空字符串
 */
export function getStatusText(code: number): string {
  switch (code) {
    case HttpStatus.Continue:
      return 'Continue';
    case HttpStatus.SwitchingProtocols:
      return 'Switching Protocols';
    case HttpStatus.Processing:
      return 'Processing';
    case HttpStatus.EarlyHints:
      return 'Early Hints';
    case HttpStatus.OK:
      return 'OK';
    case HttpStatus.Created:
      return 'Created';
    case HttpStatus.Accepted:
      return 'Accepted';
    case HttpStatus.NonAuthoritativeInfo:
      return 'Non-Authoritative Information';
    case HttpStatus.NoContent:
      return 'No Content';
    case HttpStatus.ResetContent:
      return 'Reset Content';
    case HttpStatus.PartialContent:
      return 'Partial Content';
    case HttpStatus.MultiStatus:
      return 'Multi-Status';
    case HttpStatus.AlreadyReported:
      return 'Already Reported';
    case HttpStatus.IMUsed:
      return 'IM Used';
    case HttpStatus.MultipleChoices:
      return 'Multiple Choices';
    case HttpStatus.MovedPermanently:
      return 'Moved Permanently';
    case HttpStatus.Found:
      return 'Found';
    case HttpStatus.SeeOther:
      return 'See Other';
    case HttpStatus.NotModified:
      return 'Not Modified';
    case HttpStatus.UseProxy:
      return 'Use Proxy';
    case HttpStatus.TemporaryRedirect:
      return 'Temporary Redirect';
    case HttpStatus.PermanentRedirect:
      return 'Permanent Redirect';
    case HttpStatus.BadRequest:
      return 'Bad Request';
    case HttpStatus.Unauthorized:
      return 'Unauthorized';
    case HttpStatus.PaymentRequired:
      return 'Payment Required';
    case HttpStatus.Forbidden:
      return 'Forbidden';
    case HttpStatus.NotFound:
      return 'Not Found';
    case HttpStatus.MethodNotAllowed:
      return 'Method Not Allowed';
    case HttpStatus.NotAcceptable:
      return 'Not Acceptable';
    case HttpStatus.ProxyAuthRequired:
      return 'Proxy Authentication Required';
    case HttpStatus.RequestTimeout:
      return 'Request Timeout';
    case HttpStatus.Conflict:
      return 'Conflict';
    case HttpStatus.Gone:
      return 'Gone';
    case HttpStatus.LengthRequired:
      return 'Length Required';
    case HttpStatus.PreconditionFailed:
      return 'Precondition Failed';
    case HttpStatus.RequestEntityTooLarge:
      return 'Request Entity Too Large';
    case HttpStatus.RequestURITooLong:
      return 'Request URI Too Long';
    case HttpStatus.UnsupportedMediaType:
      return 'Unsupported Media Type';
    case HttpStatus.RequestedRangeNotSatisfiable:
      return 'Requested Range Not Satisfiable';
    case HttpStatus.ExpectationFailed:
      return 'Expectation Failed';
    case HttpStatus.Teapot:
      return "I'm a teapot";
    case HttpStatus.MisdirectedRequest:
      return 'Misdirected Request';
    case HttpStatus.UnprocessableEntity:
      return 'Unprocessable Entity';
    case HttpStatus.Locked:
      return 'Locked';
    case HttpStatus.FailedDependency:
      return 'Failed Dependency';
    case HttpStatus.TooEarly:
      return 'Too Early';
    case HttpStatus.UpgradeRequired:
      return 'Upgrade Required';
    case HttpStatus.PreconditionRequired:
      return 'Precondition Required';
    case HttpStatus.TooManyRequests:
      return 'Too Many Requests';
    case HttpStatus.RequestHeaderFieldsTooLarge:
      return 'Request Header Fields Too Large';
    case HttpStatus.UnavailableForLegalReasons:
      return 'Unavailable For Legal Reasons';
    case HttpStatus.InternalServerError:
      return 'Internal Server Error';
    case HttpStatus.NotImplemented:
      return 'Not Implemented';
    case HttpStatus.BadGateway:
      return 'Bad Gateway';
    case HttpStatus.ServiceUnavailable:
      return 'Service Unavailable';
    case HttpStatus.GatewayTimeout:
      return 'Gateway Timeout';
    case HttpStatus.HTTPVersionNotSupported:
      return 'HTTP Version Not Supported';
    case HttpStatus.VariantAlsoNegotiates:
      return 'Variant Also Negotiates';
    case HttpStatus.InsufficientStorage:
      return 'Insufficient Storage';
    case HttpStatus.LoopDetected:
      return 'Loop Detected';
    case HttpStatus.NotExtended:
      return 'Not Extended';
    case HttpStatus.NetworkAuthenticationRequired:
      return 'Network Authentication Required';
    default:
      return '';
  }
}

/**
 * 获取 HTTP 状态码对应的中文描述
 * @param code HTTP 状态码
 * @returns 状态码的中文描述，如果未知则返回空字符串
 */
export function getStatusTextCN(code: number): string {
  switch (code) {
    case HttpStatus.Continue:
      return '继续';
    case HttpStatus.SwitchingProtocols:
      return '切换协议';
    case HttpStatus.Processing:
      return '处理中';
    case HttpStatus.EarlyHints:
      return '早期提示';
    case HttpStatus.OK:
      return '成功';
    case HttpStatus.Created:
      return '已创建';
    case HttpStatus.Accepted:
      return '已接受';
    case HttpStatus.NonAuthoritativeInfo:
      return '非授权信息';
    case HttpStatus.NoContent:
      return '无内容';
    case HttpStatus.ResetContent:
      return '重置内容';
    case HttpStatus.PartialContent:
      return '部分内容';
    case HttpStatus.MultiStatus:
      return '多状态';
    case HttpStatus.AlreadyReported:
      return '已报告';
    case HttpStatus.IMUsed:
      return 'IM 已使用';
    case HttpStatus.MultipleChoices:
      return '多种选择';
    case HttpStatus.MovedPermanently:
      return '永久移动';
    case HttpStatus.Found:
      return '临时重定向';
    case HttpStatus.SeeOther:
      return '查看其他位置';
    case HttpStatus.NotModified:
      return '未修改';
    case HttpStatus.UseProxy:
      return '使用代理';
    case HttpStatus.TemporaryRedirect:
      return '临时重定向';
    case HttpStatus.PermanentRedirect:
      return '永久重定向';
    case HttpStatus.BadRequest:
      return '错误请求';
    case HttpStatus.Unauthorized:
      return '未授权';
    case HttpStatus.PaymentRequired:
      return '需要付款';
    case HttpStatus.Forbidden:
      return '禁止访问';
    case HttpStatus.NotFound:
      return '未找到';
    case HttpStatus.MethodNotAllowed:
      return '方法不允许';
    case HttpStatus.NotAcceptable:
      return '不可接受';
    case HttpStatus.ProxyAuthRequired:
      return '需要代理身份验证';
    case HttpStatus.RequestTimeout:
      return '请求超时';
    case HttpStatus.Conflict:
      return '冲突';
    case HttpStatus.Gone:
      return '已删除';
    case HttpStatus.LengthRequired:
      return '需要长度';
    case HttpStatus.PreconditionFailed:
      return '前置条件失败';
    case HttpStatus.RequestEntityTooLarge:
      return '请求实体过大';
    case HttpStatus.RequestURITooLong:
      return '请求 URI 过长';
    case HttpStatus.UnsupportedMediaType:
      return '不支持的媒体类型';
    case HttpStatus.RequestedRangeNotSatisfiable:
      return '请求范围不符合要求';
    case HttpStatus.ExpectationFailed:
      return '期望失败';
    case HttpStatus.Teapot:
      return '我是茶壶';
    case HttpStatus.MisdirectedRequest:
      return '请求被误导';
    case HttpStatus.UnprocessableEntity:
      return '无法处理的实体';
    case HttpStatus.Locked:
      return '已锁定';
    case HttpStatus.FailedDependency:
      return '失败的依赖';
    case HttpStatus.TooEarly:
      return '过早';
    case HttpStatus.UpgradeRequired:
      return '需要升级';
    case HttpStatus.PreconditionRequired:
      return '需要前置条件';
    case HttpStatus.TooManyRequests:
      return '请求过多';
    case HttpStatus.RequestHeaderFieldsTooLarge:
      return '请求头字段过大';
    case HttpStatus.UnavailableForLegalReasons:
      return '因法律原因不可用';
    case HttpStatus.InternalServerError:
      return '内部服务器错误';
    case HttpStatus.NotImplemented:
      return '未实现';
    case HttpStatus.BadGateway:
      return '错误网关';
    case HttpStatus.ServiceUnavailable:
      return '服务不可用';
    case HttpStatus.GatewayTimeout:
      return '网关超时';
    case HttpStatus.HTTPVersionNotSupported:
      return 'HTTP 版本不支持';
    case HttpStatus.VariantAlsoNegotiates:
      return '变体也协商';
    case HttpStatus.InsufficientStorage:
      return '存储空间不足';
    case HttpStatus.LoopDetected:
      return '检测到循环';
    case HttpStatus.NotExtended:
      return '未扩展';
    case HttpStatus.NetworkAuthenticationRequired:
      return '需要网络身份验证';
    default:
      return '';
  }
}

export default HttpStatus;