package com.smartrice.gis.algorithm.progress;

import com.fasterxml.jackson.annotation.JsonAlias;
import lombok.Data;

import java.util.Map;

/**
 * 算法进度总线统一 envelope（Python Redis Pub ↔ Java SSE）。
 * <p>
 * {@code type} 标识算法域，便于多算法复用同一频道；{@code platformTaskId} 为平台侧任务雪花 ID（字符串）。
 */
@Data
public class AlgorithmProgressEvent {

    /** 算法类型，如 rgb_prescription / satellite_prescription */
    private String type;

    /** progress | succeeded | failed | heartbeat */
    @JsonAlias("action")
    private String event;

    /** 平台任务 ID（雪花，字符串） */
    private String platformTaskId;

    /** 算法侧进度任务 ID（如 Redis progress UUID） */
    private String algorithmTaskId;

    private Integer progress;

    private String message;

    private Integer stage;

    /** Unix 秒 */
    private Long ts;

    private Map<String, Object> payload;
}
