package com.smartrice.gis.algorithm.messaging;

import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import lombok.Data;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 算法总线统一消息体（与 备注/路由表规则.txt 一致）。
 */
@Data
@JsonIgnoreProperties(ignoreUnknown = true)
public class AlgorithmMessageEnvelope {
    private String messageId;
    private String type;
    /** 命令/事件动作；兼容 Python progress_bus 历史字段 {@code event}。 */
    @JsonAlias("event")
    private String action;
    private String platformTaskId;
    private String algorithmTaskId;
    private String runId;
    private Integer progress;
    private String message;
    private Integer stage;
    private Map<String, Object> payload = new LinkedHashMap<>();
    private Long ts;

    public void validateRequired() {
        if (messageId == null || messageId.isBlank()) {
            throw new IllegalArgumentException("messageId required");
        }
        if (type == null || type.isBlank()) {
            throw new IllegalArgumentException("type required");
        }
        if (action == null || action.isBlank()) {
            throw new IllegalArgumentException("action required");
        }
        if (platformTaskId == null || platformTaskId.isBlank()) {
            throw new IllegalArgumentException("platformTaskId required");
        }
        if (ts == null) {
            throw new IllegalArgumentException("ts required");
        }
    }
}
