package com.smartrice.gis.algorithm.progress;

import lombok.extern.slf4j.Slf4j;
import org.springframework.http.MediaType;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.IOException;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.Supplier;

/**
 * 按平台任务 ID 扇出算法进度 SSE。
 * <p>
 * 与算法类型解耦：订阅方只按 {@code platformTaskId} 收事件，事件体内带 {@code type}。
 */
@Slf4j
@Component
public class AlgorithmProgressSseHub {

    /** 0 = 不超时；由客户端断开或终态 complete 回收 */
    private static final long SSE_TIMEOUT_MS = 0L;

    private final ConcurrentHashMap<String, CopyOnWriteArrayList<SseEmitter>> emittersByTask =
            new ConcurrentHashMap<>();

    public SseEmitter subscribe(String platformTaskId) {
        return subscribe(platformTaskId, null);
    }

    /**
     * Register first, then read and replay durable state. This ordering closes
     * the race where a task reaches terminal state between a DB read and
     * emitter registration.
     */
    public SseEmitter subscribeAfterRegister(
            String platformTaskId, Supplier<AlgorithmProgressEvent> currentStateSupplier) {
        SseEmitter emitter = subscribe(platformTaskId, null);
        try {
            replayCurrentState(platformTaskId, emitter,
                    currentStateSupplier == null ? null : currentStateSupplier.get());
            return emitter;
        } catch (RuntimeException ex) {
            removeEmitter(platformTaskId, emitter);
            emitter.completeWithError(ex);
            throw ex;
        }
    }

    /**
     * Subscribe and immediately replay the current durable task state.
     * A terminal snapshot is delivered once and closes the stream; a running
     * snapshot remains subscribed for subsequent Redis progress events.
     */
    public SseEmitter subscribe(String platformTaskId, AlgorithmProgressEvent currentState) {
        if (!StringUtils.hasText(platformTaskId)) {
            throw new IllegalArgumentException("platformTaskId required");
        }
        String key = platformTaskId.trim();
        SseEmitter emitter = new SseEmitter(SSE_TIMEOUT_MS);
        emittersByTask.computeIfAbsent(key, k -> new CopyOnWriteArrayList<>()).add(emitter);

        Runnable remove = () -> removeEmitter(key, emitter);
        emitter.onCompletion(remove);
        emitter.onTimeout(remove);
        emitter.onError(e -> remove.run());

        try {
            emitter.send(SseEmitter.event()
                    .name("connected")
                    .data(Map.of(
                            "type", "bus",
                            "event", "connected",
                            "platformTaskId", key,
                            "ts", System.currentTimeMillis() / 1000L
                    ), MediaType.APPLICATION_JSON));
            if (currentState != null && StringUtils.hasText(currentState.getEvent())) {
                sendEvent(emitter, currentState.getEvent(), currentState);
                if (isTerminal(currentState.getEvent())) {
                    completeAll(key);
                }
            }
        } catch (IOException ex) {
            remove.run();
            emitter.completeWithError(ex);
        }
        return emitter;
    }

    public void publish(AlgorithmProgressEvent event) {
        if (event == null || !StringUtils.hasText(event.getPlatformTaskId())) {
            return;
        }
        String key = event.getPlatformTaskId().trim();
        List<SseEmitter> list = emittersByTask.get(key);
        if (list == null || list.isEmpty()) {
            return;
        }
        String eventName = StringUtils.hasText(event.getEvent()) ? event.getEvent() : "message";
        for (SseEmitter emitter : list) {
            try {
                sendEvent(emitter, eventName, event);
            } catch (Exception ex) {
                log.debug("operation=ALGORITHM_SSE_SEND outcome=FAILED platformTaskId={} errorClass={}",
                        key, ex.getClass().getSimpleName());
                removeEmitter(key, emitter);
                try {
                    emitter.complete();
                } catch (Exception ignored) {
                    // ignore
                }
            }
        }
        if (isTerminal(eventName)) {
            completeAll(key);
        }
    }

    private void replayCurrentState(
            String platformTaskId, SseEmitter emitter, AlgorithmProgressEvent currentState) {
        if (currentState == null || !StringUtils.hasText(currentState.getEvent())) {
            return;
        }
        CopyOnWriteArrayList<SseEmitter> active = emittersByTask.get(platformTaskId);
        // A terminal event may have completed and removed this emitter while
        // the durable-state supplier was running. Never replay a stale state.
        if (active == null || !active.contains(emitter)) {
            return;
        }
        try {
            sendEvent(emitter, currentState.getEvent(), currentState);
            if (isTerminal(currentState.getEvent())) {
                removeEmitter(platformTaskId, emitter);
                emitter.complete();
            }
        } catch (Exception ex) {
            removeEmitter(platformTaskId, emitter);
            emitter.completeWithError(ex);
        }
    }

    /** Heartbeat is transport-only and never represents business progress. */
    @Scheduled(fixedDelayString = "${smart-rice.algorithm.sse-heartbeat-ms:15000}")
    public void sendHeartbeat() {
        long now = System.currentTimeMillis() / 1000L;
        for (Map.Entry<String, CopyOnWriteArrayList<SseEmitter>> entry : emittersByTask.entrySet()) {
            String key = entry.getKey();
            for (SseEmitter emitter : entry.getValue()) {
                try {
                    sendEvent(emitter, "heartbeat", Map.of(
                            "type", "bus",
                            "event", "heartbeat",
                            "platformTaskId", key,
                            "ts", now
                    ));
                } catch (Exception ex) {
                    removeEmitter(key, emitter);
                    try {
                        emitter.complete();
                    } catch (Exception ignored) {
                        // ignore
                    }
                }
            }
        }
    }

    public int activeConnectionCount() {
        return emittersByTask.values().stream().mapToInt(List::size).sum();
    }

    private static boolean isTerminal(String eventName) {
        return "succeeded".equals(eventName)
                || "failed".equals(eventName)
                || "cancelled".equals(eventName);
    }

    private static void sendEvent(SseEmitter emitter, String eventName, Object data) throws IOException {
        emitter.send(SseEmitter.event()
                .name(eventName)
                .data(data, MediaType.APPLICATION_JSON));
    }

    private void completeAll(String key) {
        List<SseEmitter> list = emittersByTask.remove(key);
        if (list == null) {
            return;
        }
        for (SseEmitter emitter : list) {
            try {
                emitter.complete();
            } catch (Exception ignored) {
                // ignore
            }
        }
    }

    private void removeEmitter(String key, SseEmitter emitter) {
        CopyOnWriteArrayList<SseEmitter> list = emittersByTask.get(key);
        if (list == null) {
            return;
        }
        list.remove(emitter);
        if (list.isEmpty()) {
            emittersByTask.remove(key, list);
        }
    }
}
