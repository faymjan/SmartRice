package com.smartrice.gis.web.system;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import com.smartrice.gis.common.response.Result;
import com.smartrice.gis.service.RustFsObjectService;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;

import java.util.concurrent.CompletableFuture;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class RustFsControllerRedactionTest {

    @Test
    void objectStorageFailureDoesNotReflectOrLogDependencySecret() {
        RustFsObjectService service = mock(RustFsObjectService.class);
        when(service.exists("prescription/safe-object"))
                .thenReturn(CompletableFuture.failedFuture(
                        new IllegalStateException("endpoint credential TEST_ACCESS_KEY_abc123")));
        RustFsController controller = new RustFsController(service);
        Logger logger = (Logger) LoggerFactory.getLogger(RustFsController.class);
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);

        try {
            Result<Boolean> result = controller.exists("prescription/safe-object").join();
            assertEquals(500, result.getCode());
            assertEquals("检查对象失败", result.getMsg());
            String emitted = appender.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .reduce("", (left, right) -> left + "\n" + right);
            assertFalse(emitted.contains("TEST_ACCESS_KEY_abc123"));
            assertFalse(result.toString().contains("TEST_ACCESS_KEY_abc123"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
