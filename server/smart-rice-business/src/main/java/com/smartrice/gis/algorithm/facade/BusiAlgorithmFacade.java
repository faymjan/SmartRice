package com.smartrice.gis.algorithm.facade;

import com.smartrice.gis.models.vo.busi.BusiPrescriptionTaskVO;

/**
 * 算法调用门面：按算法模式解耦具体 Strategy。
 */
public interface BusiAlgorithmFacade {
    BusiPrescriptionTaskVO generate(Long taskId);

    void cancel(Long taskId);
}
