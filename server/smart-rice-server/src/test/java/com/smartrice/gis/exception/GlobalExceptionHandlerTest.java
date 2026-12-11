package com.smartrice.gis.exception;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import com.smartrice.gis.common.response.Result;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import jakarta.servlet.DispatcherType;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.web.context.request.RequestContextHolder;
import org.springframework.web.context.request.ServletRequestAttributes;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GlobalExceptionHandlerTest {

    private final GlobalExceptionHandler handler = new GlobalExceptionHandler();

    @Test
    void internalBusinessFailureUsesHttpStatusAndRedactsDetails() {
        Logger logger = (Logger) LoggerFactory.getLogger(GlobalExceptionHandler.class);
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);
        ResponseEntity<Result<?>> response = handler.handleBusinessException(
                new BusinessException(500, "C:\\secret\\private-key.pem TEST_SECRET_PASSWORD_9f31"));

        try {
            assertEquals(500, response.getStatusCode().value());
            assertNotNull(response.getBody());
            assertEquals(500, response.getBody().getCode());
            assertEquals("服务器内部错误", response.getBody().getMsg());
            assertFalse(response.getBody().getMsg().contains("secret"));
            String emitted = appender.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .reduce("", (left, right) -> left + "\n" + right);
            assertFalse(emitted.contains("private-key"));
            assertFalse(emitted.contains("TEST_SECRET_PASSWORD_9f31"));
            assertFalse(emitted.contains("exception="));
            assertFalse(emitted.contains("Throwable"));
            assertFalse(emitted.contains("at com."));
            assertTrue(emitted.contains("requestId="));
            assertTrue(emitted.contains("endpoint="));
            assertTrue(emitted.contains("errorClass="));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }

    @Test
    void safeClientBusinessFailureKeepsActionableMessage() {
        ResponseEntity<Result<?>> response = handler.handleBusinessException(
                new BusinessException(404, "处方任务不存在"));

        assertEquals(404, response.getStatusCode().value());
        assertNotNull(response.getBody());
        assertEquals("处方任务不存在", response.getBody().getMsg());
    }

    @Test
    void illegalArgumentDetailsAreNotReflected() {
        ResponseEntity<Result<?>> response = handler.handleIllegalArgumentException(
                new IllegalArgumentException("file=C:\\sensitive\\data.tif TEST_BEARER_TOKEN_7c22"));

        assertEquals(400, response.getStatusCode().value());
        assertNotNull(response.getBody());
        assertEquals("请求参数无效", response.getBody().getMsg());
    }

    @Test
    void genericDependencyFailureKeepsClassificationWithoutSecretText() {
        Logger logger = (Logger) LoggerFactory.getLogger(GlobalExceptionHandler.class);
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);
        try {
            ResponseEntity<Result<?>> responseEntity = handler.handleException(
                    new IllegalStateException("redis password TEST_SECRET_PASSWORD_9f31"));
            Result<?> result = responseEntity.getBody();
            assertEquals(500, result.getCode());
            assertEquals("服务器内部错误", result.getMsg());
            String emitted = appender.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .reduce("", (left, right) -> left + "\n" + right);
            assertFalse(emitted.contains("TEST_SECRET_PASSWORD_9f31"));
            assertTrue(emitted.contains("errorClass=java.lang.IllegalStateException"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }

    @Test
    void committedSseResponseDoesNotReceiveASecondJsonError() throws Exception {
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/business/busi/prescription-task/1/events");
        request.setDispatcherType(DispatcherType.ASYNC);
        MockHttpServletResponse response = new MockHttpServletResponse();
        response.setContentType("text/event-stream");
        response.getOutputStream().write("data: connected\n\n".getBytes());
        response.flushBuffer();
        RequestContextHolder.setRequestAttributes(new ServletRequestAttributes(request, response));
        try {
            assertNull(handler.handleException(new IllegalStateException("async error")));
            assertEquals(200, response.getStatus());
            assertTrue(response.getContentAsString().startsWith("data: connected"));
        } finally {
            RequestContextHolder.resetRequestAttributes();
        }
    }
}
