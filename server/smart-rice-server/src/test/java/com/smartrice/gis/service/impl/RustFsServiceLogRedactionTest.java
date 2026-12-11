package com.smartrice.gis.service.impl;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.PutObjectRequest;

import java.io.ByteArrayInputStream;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;

class RustFsServiceLogRedactionTest {

    @Test
    void objectStorageFailureDoesNotLogObjectKeyOrDependencySecret() {
        S3Client client = mock(S3Client.class);
        doThrow(new IllegalStateException("access key TEST_ACCESS_KEY_abc123"))
                .when(client).putObject(any(PutObjectRequest.class), any(RequestBody.class));
        RustFsSyncServiceImpl service = new RustFsSyncServiceImpl(client);
        Logger logger = (Logger) LoggerFactory.getLogger(RustFsSyncServiceImpl.class);
        ListAppender<ILoggingEvent> appender = new ListAppender<>();
        appender.start();
        logger.addAppender(appender);
        try {
            assertThrows(Exception.class, () -> service.upload(
                    "smart-rice-images",
                    "TEST_QUERY_TOKEN_xyz987/private.tif",
                    new ByteArrayInputStream(new byte[]{1}),
                    1,
                    "image/tiff").join());
            String emitted = appender.list.stream()
                    .map(ILoggingEvent::getFormattedMessage)
                    .reduce("", (left, right) -> left + "\n" + right);
            assertFalse(emitted.contains("TEST_ACCESS_KEY_abc123"));
            assertFalse(emitted.contains("TEST_QUERY_TOKEN_xyz987"));
            assertTrue(emitted.contains("errorClass=IllegalStateException"));
            assertTrue(emitted.contains("storageOperation=UPLOAD"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }
}
