package com.smartrice.gis.algorithm.progress;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.algorithm.messaging.AlgorithmMessageEnvelope;
import com.smartrice.gis.algorithm.messaging.AlgorithmRedisMessageRouter;
import com.smartrice.gis.constants.RedisKeys;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.connection.Message;
import org.springframework.data.redis.connection.MessageListener;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import java.nio.charset.StandardCharsets;

/**
 * Redis Pub/Sub → SSE 扇出；并经 Router 回写 busi（A3）。
 * <p>
 * 旧 PrescriptionAnalyzeService / Analyze Facade 已删除；进度仅走消息化 busi 回写。
 */
@Slf4j
@Component
public class AlgorithmProgressRedisSubscriber implements MessageListener {

    @Resource
    private ObjectMapper objectMapper;

    @Resource
    private AlgorithmProgressSseHub algorithmProgressSseHub;

    @Resource
    private AlgorithmRedisMessageRouter messageRouter;

    @Override
    public void onMessage(Message message, byte[] pattern) {
        String raw;
        try {
            raw = new String(message.getBody(), StandardCharsets.UTF_8);
        } catch (Exception ex) {
            log.warn("operation=ALGORITHM_PROGRESS_DECODE outcome=FAILED errorClass={}",
                    ex.getClass().getSimpleName());
            return;
        }
        AlgorithmProgressEvent event;
        try {
            event = objectMapper.readValue(raw, AlgorithmProgressEvent.class);
        } catch (Exception ex) {
            log.warn("operation=ALGORITHM_PROGRESS_PARSE outcome=FAILED errorClass={}",
                    ex.getClass().getSimpleName());
            return;
        }
        if (event == null || !StringUtils.hasText(event.getPlatformTaskId())) {
            return;
        }
        // Durable task state is authoritative. Persist it before exposing a
        // terminal notification, so an immediate frontend result fetch cannot
        // observe RUNNING after receiving succeeded/failed.
        boolean persisted = dispatchBusiUpdate(raw);
        if (persisted) {
            algorithmProgressSseHub.publish(event);
        } else {
            log.warn("algorithm SSE event suppressed because durable state update failed taskId={} event={}",
                    event.getPlatformTaskId(), event.getEvent());
        }
    }

    /** 用 Router.parseEnvelope 归一化后分发到 Strategy（写 busi_*）。 */
    private boolean dispatchBusiUpdate(String raw) {
        try {
            AlgorithmMessageEnvelope env = messageRouter.parseEnvelope(raw);
            if (!StringUtils.hasText(env.getAction())) {
                return false;
            }
            // 仅事件类 action，忽略误入的 start/cancel
            String action = env.getAction();
            if ("start".equals(action) || "cancel".equals(action)) {
                return false;
            }
            messageRouter.dispatchEvent(env);
            return true;
        } catch (Exception ex) {
            log.warn("operation=ALGORITHM_PROGRESS_DISPATCH outcome=FAILED errorClass={}",
                    ex.getClass().getSimpleName());
            return false;
        }
    }

    private static String truncate(String s) {
        if (s == null) {
            return "";
        }
        return s.length() <= 200 ? s : s.substring(0, 200) + "...";
    }

    /** 供配置类引用频道名，避免魔法字符串散落。 */
    public static String channel() {
        return RedisKeys.ALGORITHM_PROGRESS_CHANNEL;
    }
}
