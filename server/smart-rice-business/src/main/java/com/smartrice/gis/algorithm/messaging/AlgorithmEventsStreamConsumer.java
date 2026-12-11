package com.smartrice.gis.algorithm.messaging;

import com.smartrice.gis.constants.RedisKeys;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.connection.stream.Consumer;
import org.springframework.data.redis.connection.stream.MapRecord;
import org.springframework.data.redis.connection.stream.ReadOffset;
import org.springframework.data.redis.connection.stream.StreamOffset;
import org.springframework.data.redis.connection.stream.StreamReadOptions;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.net.InetAddress;
import java.time.Duration;
import java.util.List;
import java.util.UUID;

/**
 * 轮询消费 algorithm events Stream，分发给 Router 写 busi。
 * SSE 由 Pub/Sub（events:pubsub）旁路负责，避免双写重复推送。
 */
@Slf4j
@Component
public class AlgorithmEventsStreamConsumer {

    @Resource
    private StringRedisTemplate stringRedisTemplate;

    @Resource
    private AlgorithmRedisMessageRouter messageRouter;

    private String consumerName;

    @PostConstruct
    public void init() {
        try {
            consumerName = "java:" + InetAddress.getLocalHost().getHostName() + ":" + UUID.randomUUID().toString().substring(0, 8);
        } catch (Exception e) {
            consumerName = "java:unknown:" + UUID.randomUUID().toString().substring(0, 8);
        }
        try {
            stringRedisTemplate.opsForStream().createGroup(
                    RedisKeys.ALGORITHM_EVENTS_STREAM, RedisKeys.ALGORITHM_EVENTS_GROUP);
        } catch (Exception e) {
            log.debug("operation=ALGORITHM_EVENT_GROUP_CREATE outcome=SKIPPED errorClass={}",
                    e.getClass().getSimpleName());
        }
    }

    @Scheduled(fixedDelayString = "${smart-rice.algorithm.events-poll-ms:1000}")
    public void poll() {
        try {
            @SuppressWarnings("unchecked")
            List<MapRecord<String, Object, Object>> records = stringRedisTemplate.opsForStream().read(
                    Consumer.from(RedisKeys.ALGORITHM_EVENTS_GROUP, consumerName),
                    StreamReadOptions.empty().count(20).block(Duration.ofMillis(200)),
                    StreamOffset.create(RedisKeys.ALGORITHM_EVENTS_STREAM, ReadOffset.lastConsumed()));
            if (records == null || records.isEmpty()) {
                return;
            }
            for (MapRecord<String, Object, Object> record : records) {
                Object raw = record.getValue().get("payload");
                if (raw == null) {
                    continue;
                }
                try {
                    AlgorithmMessageEnvelope env = messageRouter.parseEnvelope(String.valueOf(raw));
                    messageRouter.dispatchEvent(env);
                    stringRedisTemplate.opsForStream().acknowledge(
                            RedisKeys.ALGORITHM_EVENTS_STREAM, RedisKeys.ALGORITHM_EVENTS_GROUP, record.getId());
                } catch (Exception e) {
                    log.warn("operation=ALGORITHM_EVENT_CONSUME outcome=FAILED errorClass={}",
                            e.getClass().getSimpleName());
                }
            }
        } catch (Exception e) {
            log.debug("operation=ALGORITHM_EVENT_POLL outcome=SKIPPED errorClass={}",
                    e.getClass().getSimpleName());
        }
    }
}
