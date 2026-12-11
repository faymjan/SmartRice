package com.smartrice.gis.service.busi.impl;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.enums.PrescriptionAlgorithmModeEnum;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Map;

/** Bounds the UAV source preview to a committed upload and its COG attempt. */
public final class UavSourcePreviewContract {
    private UavSourcePreviewContract() {}

    public static boolean supports(String mode) {
        return PrescriptionAlgorithmModeEnum.RGB.getCode().equals(mode)
                || PrescriptionAlgorithmModeEnum.UAV_MULTISPECTRAL.getCode().equals(mode);
    }

    public static void requireCommittedImage(Path expected, Path actual, Long committedSize) {
        try {
            if (committedSize == null || committedSize <= 0 || !expected.equals(actual)
                    || !Files.isRegularFile(actual) || Files.size(actual) != committedSize) {
                throw new BusinessException(404, "输入影像尚未完整提交");
            }
        } catch (BusinessException e) {
            throw e;
        } catch (Exception e) {
            throw new BusinessException(404, "输入影像尚未完整提交");
        }
    }

    public static void requireBoundCog(Map<String, Object> cog, Long fileId, String sourcePath) {
        if (fileId == null || sourcePath == null || cog == null
                || !"image".equals(String.valueOf(cog.get("fileRole")))
                || !"INPUT_COG".equals(String.valueOf(cog.get("cogPurpose")))
                || !String.valueOf(fileId).equals(String.valueOf(cog.get("sourceFileId")))
                || !Paths.get(sourcePath).toAbsolutePath().normalize().toString()
                    .equals(String.valueOf(cog.get("sourcePath")))) {
            throw new BusinessException(404, "输入影像 COG 与当前源文件不匹配");
        }
    }
}
