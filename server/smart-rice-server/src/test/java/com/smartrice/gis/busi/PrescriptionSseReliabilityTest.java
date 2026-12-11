package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.algorithm.messaging.AlgorithmMessageEnvelope;
import com.smartrice.gis.algorithm.progress.AlgorithmProgressRedisSubscriber;
import com.smartrice.gis.algorithm.messaging.AlgorithmRedisMessageRouter;
import com.smartrice.gis.algorithm.progress.AlgorithmProgressEvent;
import com.smartrice.gis.algorithm.progress.AlgorithmProgressSseHub;
import org.junit.jupiter.api.Test;
import org.springframework.data.redis.connection.Message;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PrescriptionSseReliabilityTest {

    @Test
    void redisSubscriber_persistsBeforePublishingTerminalEvent() throws Exception {
        AlgorithmProgressSseHub hub = mock(AlgorithmProgressSseHub.class);
        AlgorithmRedisMessageRouter router = mock(AlgorithmRedisMessageRouter.class);
        AlgorithmProgressRedisSubscriber subscriber = subscriber(hub, router);
        String raw = eventJson("succeeded");
        AlgorithmMessageEnvelope envelope = envelope("succeeded");
        when(router.parseEnvelope(raw)).thenReturn(envelope);
        Message message = message(raw);

        subscriber.onMessage(message, new byte[0]);

        var ordered = inOrder(router, hub);
        ordered.verify(router).dispatchEvent(envelope);
        ordered.verify(hub).publish(org.mockito.ArgumentMatchers.any(AlgorithmProgressEvent.class));
    }

    @Test
    void redisSubscriber_suppressesSseWhenDurableUpdateFails() throws Exception {
        AlgorithmProgressSseHub hub = mock(AlgorithmProgressSseHub.class);
        AlgorithmRedisMessageRouter router = mock(AlgorithmRedisMessageRouter.class);
        AlgorithmProgressRedisSubscriber subscriber = subscriber(hub, router);
        String raw = eventJson("failed");
        AlgorithmMessageEnvelope envelope = envelope("failed");
        when(router.parseEnvelope(raw)).thenReturn(envelope);
        org.mockito.Mockito.doThrow(new IllegalStateException("db unavailable"))
                .when(router).dispatchEvent(envelope);

        subscriber.onMessage(message(raw), new byte[0]);

        verify(hub, never()).publish(org.mockito.ArgumentMatchers.any());
    }

    @Test
    void terminalSnapshot_isReplayedAndDoesNotLeakConnection() {
        AlgorithmProgressSseHub hub = new AlgorithmProgressSseHub();
        hub.subscribe("101", progress("101", "succeeded"));
        assertEquals(0, hub.activeConnectionCount());
    }

    @Test
    void fiveConnections_heartbeatThenTerminal_areAllReleased() {
        AlgorithmProgressSseHub hub = new AlgorithmProgressSseHub();
        for (int i = 0; i < 5; i++) {
            hub.subscribe("202", progress("202", "progress"));
        }
        assertEquals(5, hub.activeConnectionCount());
        hub.sendHeartbeat();
        assertEquals(5, hub.activeConnectionCount());
        hub.publish(progress("202", "failed"));
        assertEquals(0, hub.activeConnectionCount());
    }

    @Test
    void cancelled_isTerminalAndReleasesConnections() {
        AlgorithmProgressSseHub hub = new AlgorithmProgressSseHub();
        hub.subscribe("303", progress("303", "progress"));
        hub.publish(progress("303", "cancelled"));
        assertEquals(0, hub.activeConnectionCount());
    }

    @Test
    void actionField_isAcceptedAsExistingTerminalEventContract() throws Exception {
        AlgorithmProgressEvent event = new ObjectMapper().readValue(
                "{\"type\":\"rgb_prescription\",\"action\":\"failed\",\"platformTaskId\":\"404\"}",
                AlgorithmProgressEvent.class);
        assertEquals("failed", event.getEvent());

        AlgorithmProgressSseHub hub = new AlgorithmProgressSseHub();
        hub.subscribe("404", progress("404", "progress"));
        hub.publish(event);
        assertEquals(0, hub.activeConnectionCount());
    }

    @Test
    void completionDuringDurableLookup_cannotBeOverwrittenByStaleRunningSnapshot() {
        AlgorithmProgressSseHub hub = new AlgorithmProgressSseHub();
        hub.subscribeAfterRegister("505", () -> {
            hub.publish(progress("505", "succeeded"));
            return progress("505", "progress");
        });
        assertEquals(0, hub.activeConnectionCount());
    }

    private static AlgorithmProgressRedisSubscriber subscriber(
            AlgorithmProgressSseHub hub, AlgorithmRedisMessageRouter router) throws Exception {
        AlgorithmProgressRedisSubscriber subscriber = new AlgorithmProgressRedisSubscriber();
        inject(subscriber, "objectMapper", new ObjectMapper());
        inject(subscriber, "algorithmProgressSseHub", hub);
        inject(subscriber, "messageRouter", router);
        return subscriber;
    }

    private static Message message(String raw) {
        Message message = mock(Message.class);
        when(message.getBody()).thenReturn(raw.getBytes(StandardCharsets.UTF_8));
        return message;
    }

    private static AlgorithmMessageEnvelope envelope(String action) {
        AlgorithmMessageEnvelope envelope = new AlgorithmMessageEnvelope();
        envelope.setMessageId("m1");
        envelope.setType("rgb_prescription");
        envelope.setAction(action);
        envelope.setPlatformTaskId("1");
        envelope.setTs(1L);
        return envelope;
    }

    private static AlgorithmProgressEvent progress(String taskId, String event) {
        AlgorithmProgressEvent value = new AlgorithmProgressEvent();
        value.setType("rgb_prescription");
        value.setEvent(event);
        value.setPlatformTaskId(taskId);
        value.setProgress("progress".equals(event) ? 50 : 100);
        value.setTs(1L);
        return value;
    }

    private static String eventJson(String event) {
        return "{\"type\":\"rgb_prescription\",\"event\":\"" + event
                + "\",\"platformTaskId\":\"1\",\"progress\":100,\"ts\":1}";
    }

    private static void inject(Object target, String fieldName, Object value) throws Exception {
        var field = target.getClass().getDeclaredField(fieldName);
        field.setAccessible(true);
        field.set(target, value);
    }
}
