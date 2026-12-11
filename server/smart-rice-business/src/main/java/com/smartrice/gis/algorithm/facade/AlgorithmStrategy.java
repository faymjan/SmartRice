package com.smartrice.gis.algorithm.facade;

import com.smartrice.gis.algorithm.messaging.AlgorithmEventHandler;
import com.smartrice.gis.algorithm.messaging.AlgorithmMessageEnvelope;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;

public interface AlgorithmStrategy extends AlgorithmEventHandler {
    void start(BusiPrescriptionTask task);

    void cancel(BusiPrescriptionTask task);

    @Override
    default void onEvent(AlgorithmMessageEnvelope envelope) {
        // 默认由具体策略覆盖终态处理
    }
}
