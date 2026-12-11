package com.smartrice.gis.service;

import java.nio.file.Path;

public interface PrescriptionTaskFileService {

    /** 本地分片 complete 后落账（mergedPath 为已合并的 image.tif 本地路径） */
    Long saveTaskImageFromChunks(Long taskId, Path mergedPath, String originalName, long fileSize);

    Path requireImagePath(Long taskId);

    /** 是否已登记主影像文件记录（不校验磁盘对象是否仍存在） */
    boolean hasInputImage(Long taskId);

    void deleteByTaskId(Long taskId);
}
