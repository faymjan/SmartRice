package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.algorithm.messaging.AlgorithmMessageActions;
import com.smartrice.gis.algorithm.messaging.AlgorithmMessageEnvelope;
import com.smartrice.gis.algorithm.messaging.AlgorithmModeTypeMapper;
import com.smartrice.gis.algorithm.messaging.AlgorithmRedisMessageRouter;
import com.smartrice.gis.constants.RedisKeys;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class AlgorithmMessagingContractTest {

    private final ObjectMapper om = new ObjectMapper();

    @Test
    void redisKeys_matchSchemeA() {
        assertEquals("smart-rice:algorithm:events:pubsub", RedisKeys.ALGORITHM_PROGRESS_CHANNEL);
        assertEquals("smart-rice:algorithm:commands", RedisKeys.ALGORITHM_COMMANDS_STREAM);
        assertEquals("smart-rice:algorithm:events", RedisKeys.ALGORITHM_EVENTS_STREAM);
        assertEquals("cg:algorithm-python", RedisKeys.ALGORITHM_COMMANDS_GROUP);
        assertEquals("cg:algorithm-java", RedisKeys.ALGORITHM_EVENTS_GROUP);
    }

    @Test
    void envelope_validateRequired() {
        AlgorithmMessageEnvelope env = new AlgorithmMessageEnvelope();
        assertThrows(IllegalArgumentException.class, env::validateRequired);
        env.setMessageId("m1");
        env.setType(AlgorithmModeTypeMapper.TYPE_RGB);
        env.setAction(AlgorithmMessageActions.START);
        env.setPlatformTaskId("123");
        env.setTs(1L);
        assertDoesNotThrow(env::validateRequired);
    }

    @Test
    void parseEnvelope_mapsEventAliasToAction_andLiftsRunId() throws Exception {
        AlgorithmRedisMessageRouter router = newRouter();
        String json = "{"
                + "\"messageId\":\"m9\","
                + "\"type\":\"rgb_prescription\","
                + "\"event\":\"succeeded\","
                + "\"platformTaskId\":\"1001\","
                + "\"ts\":1710000000,"
                + "\"payload\":{\"runId\":\"9001\"},"
                + "\"progress\":100,"
                + "\"message\":\"done\""
                + "}";
        AlgorithmMessageEnvelope env = router.parseEnvelope(json);
        assertEquals(AlgorithmMessageActions.SUCCEEDED, env.getAction());
        assertEquals("9001", env.getRunId());
        assertDoesNotThrow(env::validateRequired);
    }

    @Test
    void parseEnvelope_generatesMessageIdWhenMissing() throws Exception {
        AlgorithmRedisMessageRouter router = newRouter();
        String json = "{"
                + "\"type\":\"rgb_prescription\","
                + "\"action\":\"progress\","
                + "\"platformTaskId\":\"1\","
                + "\"ts\":1,"
                + "\"progress\":10"
                + "}";
        AlgorithmMessageEnvelope env = router.parseEnvelope(json);
        assertNotNull(env.getMessageId());
        assertFalse(env.getMessageId().isBlank());
    }

    @Test
    void router_dispatchByType() throws Exception {
        AlgorithmRedisMessageRouter router = newRouter();

        AtomicReference<AlgorithmMessageEnvelope> got = new AtomicReference<>();
        router.registerHandler(new com.smartrice.gis.algorithm.messaging.AlgorithmEventHandler() {
            @Override
            public String supportedType() {
                return AlgorithmModeTypeMapper.TYPE_RGB;
            }

            @Override
            public void onEvent(AlgorithmMessageEnvelope envelope) {
                got.set(envelope);
            }
        });

        AlgorithmMessageEnvelope env = new AlgorithmMessageEnvelope();
        env.setMessageId("m1");
        env.setType(AlgorithmModeTypeMapper.TYPE_RGB);
        env.setAction(AlgorithmMessageActions.PROGRESS);
        env.setPlatformTaskId("99");
        env.setProgress(40);
        env.setTs(2L);
        router.dispatchEvent(env);
        assertNotNull(got.get());
        assertEquals(40, got.get().getProgress());
    }

    private AlgorithmRedisMessageRouter newRouter() throws Exception {
        AlgorithmRedisMessageRouter router = new AlgorithmRedisMessageRouter();
        java.lang.reflect.Field f = AlgorithmRedisMessageRouter.class.getDeclaredField("objectMapper");
        f.setAccessible(true);
        f.set(router, om);
        return router;
    }
}
