package com.smartrice.gis.algorithm.messaging;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.constants.RedisKeys;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.connection.stream.MapRecord;
import org.springframework.data.redis.connection.stream.RecordId;
import org.springframework.data.redis.connection.stream.StreamRecords;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Java 侧算法消息路由中心：出站命令 Stream，入站按 type 分发。
 */
@Slf4j
@Component
public class AlgorithmRedisMessageRouter {

    @Resource
    private StringRedisTemplate stringRedisTemplate;

    @Resource
    private ObjectMapper objectMapper;

    private final Map<String, AlgorithmEventHandler> handlers = new ConcurrentHashMap<>();

    public void registerHandler(AlgorithmEventHandler handler) {
        if (handler == null || !StringUtils.hasText(handler.supportedType())) {
            return;
        }
        handlers.put(handler.supportedType(), handler);
    }

    public String sendCommand(String type, String action, String platformTaskId, Map<String, Object> payload) {
        AlgorithmMessageEnvelope env = new AlgorithmMessageEnvelope();
        env.setMessageId(UUID.randomUUID().toString().replace("-", ""));
        env.setType(type);
        env.setAction(action);
        env.setPlatformTaskId(platformTaskId);
        env.setPayload(payload == null ? Map.of() : payload);
        env.setTs(System.currentTimeMillis() / 1000L);
        env.validateRequired();
        try {
            String json = objectMapper.writeValueAsString(env);
            Map<String, String> body = new HashMap<>();
            body.put("payload", json);
            RecordId id = stringRedisTemplate.opsForStream().add(
                    StreamRecords.mapBacked(body).withStreamKey(RedisKeys.ALGORITHM_COMMANDS_STREAM));
            return id == null ? env.getMessageId() : id.getValue();
        } catch (Exception e) {
            throw new IllegalStateException("sendCommand failed: " + e.getMessage(), e);
        }
    }

    /** 同步分发（单测 / 消费者回调） */
    public void dispatchEvent(AlgorithmMessageEnvelope envelope) {
        if (envelope == null) {
            return;
        }
        envelope.validateRequired();
        AlgorithmEventHandler handler = handlers.get(envelope.getType());
        if (handler == null) {
            log.warn("no handler for type={}", envelope.getType());
            return;
        }
        handler.onEvent(envelope);
    }

    public AlgorithmMessageEnvelope parseEnvelope(String json) {
        try {
            com.fasterxml.jackson.databind.JsonNode root = objectMapper.readTree(json);
            AlgorithmMessageEnvelope env = objectMapper.treeToValue(root, AlgorithmMessageEnvelope.class);
            if (env == null) {
                throw new IllegalArgumentException("invalid envelope json");
            }
            // Python progress_bus 历史字段为 event；统一为 action
            if (!StringUtils.hasText(env.getAction()) && root != null && root.hasNonNull("event")) {
                env.setAction(root.get("event").asText());
            }
            if (!StringUtils.hasText(env.getMessageId())) {
                env.setMessageId(UUID.randomUUID().toString().replace("-", ""));
            }
            if (!StringUtils.hasText(env.getRunId()) && env.getPayload() != null) {
                Object rid = env.getPayload().get("runId");
                if (rid != null && StringUtils.hasText(String.valueOf(rid))) {
                    env.setRunId(String.valueOf(rid));
                }
            }
            return env;
        } catch (IllegalArgumentException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalArgumentException("invalid envelope json", e);
        }
    }

    public void handleStreamRecords(List<MapRecord<String, Object, Object>> records) {
        if (records == null) {
            return;
        }
        for (MapRecord<String, Object, Object> record : records) {
            Object raw = record.getValue().get("payload");
            if (raw == null) {
                continue;
            }
            try {
                dispatchEvent(parseEnvelope(String.valueOf(raw)));
            } catch (Exception e) {
                log.warn("operation=ALGORITHM_EVENT_DISPATCH outcome=FAILED recordId={} errorClass={}",
                        record.getId(), e.getClass().getSimpleName());
            }
        }
    }
}
