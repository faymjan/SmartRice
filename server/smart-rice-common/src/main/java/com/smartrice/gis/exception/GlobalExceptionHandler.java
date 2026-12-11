package com.smartrice.gis.exception;

import cn.dev33.satoken.exception.NotLoginException;
import cn.dev33.satoken.exception.NotRoleException;
import com.smartrice.gis.common.HttpStatus;
import com.smartrice.gis.common.response.Result;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.slf4j.MDC;
import org.springframework.validation.BindException;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.servlet.NoHandlerFoundException;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;
import org.springframework.web.servlet.HandlerMapping;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.DispatcherType;

/**
 * 全局异常处理器
 */
@Slf4j
@RestControllerAdvice
public class GlobalExceptionHandler {

    /** The proxy records the first cause and periodic outage summaries, not one stack per tile. */
    @ExceptionHandler(GeoServerUnavailableException.class)
    public ResponseEntity<Result<?>> handleGeoServerUnavailable(GeoServerUnavailableException e) {
        if (streamOrCommittedResponse()) return null;
        return ResponseEntity.status(503).body(Result.error(e.getCode(), e.getMessage()));
    }

//    private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    /**
     * 处理业务异常
     *
     * @param e 业务异常
     * @return 统一响应结果
     */
    @ExceptionHandler(BusinessException.class)
    public ResponseEntity<Result<?>> handleBusinessException(BusinessException e) {
        if (streamOrCommittedResponse()) return null;
        int status = normalizeHttpStatus(e.getCode());
        RequestLogContext context = requestLogContext();
        if (status >= 500) {
            log.error("requestId={} method={} endpoint={} status={} errorClass={}",
                    context.requestId(), context.method(), context.endpoint(), status, e.getClass().getSimpleName());
        } else {
            log.warn("requestId={} method={} endpoint={} status={} errorClass={}",
                    context.requestId(), context.method(), context.endpoint(), status, e.getClass().getSimpleName());
        }
        String publicMessage = status >= 500 ? "服务器内部错误" : e.getMessage();
        return ResponseEntity.status(status).body(Result.error(status, publicMessage));
    }

    /**
     * 处理非法参数异常
     *
     * @param e 非法参数异常
     * @return 统一响应结果
     */
    @ExceptionHandler(IllegalArgumentException.class)
    public ResponseEntity<Result<?>> handleIllegalArgumentException(IllegalArgumentException e) {
        if (streamOrCommittedResponse()) return null;
        logBoundary(HttpStatus.BAD_REQUEST.getCode(), e.getClass(), false);
        return ResponseEntity.status(HttpStatus.BAD_REQUEST.getCode())
                .body(Result.error(HttpStatus.BAD_REQUEST.getCode(), "请求参数无效"));
    }

    /** Malformed JSON is a client error; neither parser details nor body text is logged/reflected. */
    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<Result<?>> handleHttpMessageNotReadableException(HttpMessageNotReadableException e) {
        if (streamOrCommittedResponse()) return null;
        logBoundary(HttpStatus.BAD_REQUEST.getCode(), e.getClass(), false);
        return ResponseEntity.status(HttpStatus.BAD_REQUEST.getCode())
                .body(Result.error(HttpStatus.BAD_REQUEST.getCode(), "请求体格式无效"));
    }

    /**
     * 处理 Sa-Token 登录异常
     */
    @ExceptionHandler(NotLoginException.class)
    public ResponseEntity<Result<?>> handleNotLoginException(NotLoginException e) {
        if (streamOrCommittedResponse()) return null;
        logBoundary(HttpStatus.UNAUTHORIZED.getCode(), e.getClass(), false);
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED.getCode())
                .body(Result.error(HttpStatus.UNAUTHORIZED.getCode(), "未登录或登录已过期"));
    }

    /**
     * 处理 Sa-Token 角色鉴权异常
     */
    @ExceptionHandler(NotRoleException.class)
    public ResponseEntity<Result<?>> handleNotRoleException(NotRoleException e) {
        if (streamOrCommittedResponse()) return null;
        logBoundary(HttpStatus.FORBIDDEN.getCode(), e.getClass(), false);
        return ResponseEntity.status(HttpStatus.FORBIDDEN.getCode())
                .body(Result.error(HttpStatus.FORBIDDEN.getCode(), "权限不足"));
    }

    /**
     * 处理接口限流异常
     */
    @ExceptionHandler(RateLimitException.class)
    public ResponseEntity<Result<?>> handleRateLimitException(RateLimitException e) {
        if (streamOrCommittedResponse()) return null;
        logBoundary(HttpStatus.TOO_MANY_REQUESTS.getCode(), e.getClass(), false);
        return ResponseEntity.status(HttpStatus.TOO_MANY_REQUESTS.getCode())
                .body(Result.error(HttpStatus.TOO_MANY_REQUESTS.getCode(), e.getMessage()));
    }

    /**
     * 处理 @RequestBody 参数校验异常
     */
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public Result<?> handleMethodArgumentNotValidException(MethodArgumentNotValidException e) {
        if (streamOrCommittedResponse()) return null;
        FieldError fieldError = e.getBindingResult().getFieldError();
        String msg = fieldError != null ? fieldError.getDefaultMessage() : "请求参数校验失败";
        logBoundary(HttpStatus.BAD_REQUEST.getCode(), e.getClass(), false);
        return Result.error(HttpStatus.BAD_REQUEST.getCode(), msg);
    }

    /**
     * 处理表单/查询参数绑定校验异常
     */
    @ExceptionHandler(BindException.class)
    public Result<?> handleBindException(BindException e) {
        if (streamOrCommittedResponse()) return null;
        FieldError fieldError = e.getBindingResult().getFieldError();
        String msg = fieldError != null ? fieldError.getDefaultMessage() : "请求参数绑定失败";
        logBoundary(HttpStatus.BAD_REQUEST.getCode(), e.getClass(), false);
        return Result.error(HttpStatus.BAD_REQUEST.getCode(), msg);
    }

    /**
     * 处理方法级参数校验异常
     */
    @ExceptionHandler(ConstraintViolationException.class)
    public Result<?> handleConstraintViolationException(ConstraintViolationException e) {
        if (streamOrCommittedResponse()) return null;
        String msg = e.getConstraintViolations()
                .stream()
                .findFirst()
                .map(ConstraintViolation::getMessage)
                .orElse("请求参数校验失败");
        logBoundary(HttpStatus.BAD_REQUEST.getCode(), e.getClass(), false);
        return Result.error(HttpStatus.BAD_REQUEST.getCode(), msg);
    }

    /**
     * 处理资源未找到异常
     *
     * @param e 资源未找到异常
     * @return 统一响应结果
     */
    @ExceptionHandler(NoHandlerFoundException.class)
    public Result<?> handleNoHandlerFoundException(NoHandlerFoundException e) {
        if (streamOrCommittedResponse()) return null;
        logBoundary(HttpStatus.NOT_FOUND.getCode(), e.getClass(), false);
        return Result.error(HttpStatus.NOT_FOUND.getCode(), "请求的资源不存在");
    }

    /**
     * 处理 multipart 上传体积超限
     */
    @ExceptionHandler(MaxUploadSizeExceededException.class)
    public Result<?> handleMaxUploadSizeExceededException(MaxUploadSizeExceededException e) {
        if (streamOrCommittedResponse()) return null;
        logBoundary(HttpStatus.BAD_REQUEST.getCode(), e.getClass(), false);
        return Result.error(HttpStatus.BAD_REQUEST.getCode(),
                "上传文件过大，单文件不超过 2GB，请压缩影像或联系管理员调整限制");
    }

    /**
     * 处理其他所有异常
     *
     * @param e 异常
     * @return 统一响应结果
     */
    @ExceptionHandler(Exception.class)
    public ResponseEntity<Result<?>> handleException(Exception e) {
        if (streamOrCommittedResponse()) return null;
        RequestLogContext context = requestLogContext();
        log.error("requestId={} method={} endpoint={} status=500 errorClass={} errorMessage={}",
                context.requestId(), context.method(), context.endpoint(),
                e.getClass().getName(), e.getMessage(), e);
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR.getCode())
                .body(Result.error(HttpStatus.INTERNAL_SERVER_ERROR.getCode(), "服务器内部错误"));
    }

    private int normalizeHttpStatus(int code) {
        return code >= 400 && code <= 599 ? code : HttpStatus.INTERNAL_SERVER_ERROR.getCode();
    }

    private boolean streamOrCommittedResponse() {
        if (RequestContextHolder.getRequestAttributes() instanceof ServletRequestAttributes attributes) {
            HttpServletRequest request = attributes.getRequest();
            HttpServletResponse response = attributes.getResponse();
            if (response != null && (response.isCommitted()
                    || (request.getDispatcherType() == DispatcherType.ASYNC
                    && response.getContentType() != null
                    && response.getContentType().startsWith("text/event-stream")))) {
                log.warn("error response suppressed for committed or established SSE response");
                return true;
            }
        }
        return false;
    }

    private void logBoundary(int status, Class<?> errorClass, boolean error) {
        RequestLogContext context = requestLogContext();
        if (error) {
            log.error("requestId={} method={} endpoint={} status={} errorClass={}",
                    context.requestId(), context.method(), context.endpoint(), status, errorClass.getName());
        } else {
            log.warn("requestId={} method={} endpoint={} status={} errorClass={}",
                    context.requestId(), context.method(), context.endpoint(), status, errorClass.getSimpleName());
        }
    }

    private RequestLogContext requestLogContext() {
        String requestId = MDC.get("requestId");
        String method = "UNKNOWN";
        String endpoint = "UNRESOLVED";
        if (RequestContextHolder.getRequestAttributes() instanceof ServletRequestAttributes attributes) {
            HttpServletRequest request = attributes.getRequest();
            method = request.getMethod();
            Object pattern = request.getAttribute(HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
            if (pattern instanceof String value && !value.isBlank()) {
                endpoint = value;
            }
        }
        return new RequestLogContext(requestId == null ? "UNAVAILABLE" : requestId, method, endpoint);
    }

    private record RequestLogContext(String requestId, String method, String endpoint) {
    }
}
