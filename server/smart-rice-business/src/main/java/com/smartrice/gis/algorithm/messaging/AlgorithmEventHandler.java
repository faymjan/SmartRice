package com.smartrice.gis.algorithm.messaging;

/**
 * 按 envelope.type 处理入站事件（策略侧）。
 */
public interface AlgorithmEventHandler {
    String supportedType();

    void onEvent(AlgorithmMessageEnvelope envelope);
}
