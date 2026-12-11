package com.smartrice.gis.service.busi;

import com.smartrice.gis.exception.BusinessException;
import org.springframework.util.StringUtils;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Set;

/**
 * busi 产物本地路径解析（纯函数，便于单测）。
 * 约定：共享盘 {@code uploadTempDir/{taskId}/output/<file>}。
 */
public final class BusiPrescriptionArtifactPaths {

    public static final String OUTPUT_DIR = "output";
    public static final String DEFAULT_TIF = "fertilizer_rgb.tif";
    public static final String DEFAULT_PDF = "analysis_report_rgb.pdf";
    public static final String DEFAULT_PREVIEW = "prescription_preview_rgb.png";
    public static final String FALLBACK_OVERLAY = "fertilizer_overlay.png";

    private static final Set<String> ALLOWED_ARTIFACTS = Set.of(
            DEFAULT_PDF,
            DEFAULT_PREVIEW,
            FALLBACK_OVERLAY,
            "fertilizer_thematic_rgb.png",
            "agb_thematic_rgb.png",
            "pnc_thematic_rgb.png",
            "nni_thematic_rgb.png",
            "cluster_thematic_rgb.png",
            DEFAULT_TIF
    );

    private BusiPrescriptionArtifactPaths() {
    }

    public static Path taskHome(String uploadTempDir, Long taskId) {
        if (!StringUtils.hasText(uploadTempDir) || taskId == null) {
            throw new BusinessException(400, "任务目录参数无效");
        }
        return Paths.get(uploadTempDir).toAbsolutePath().normalize()
                .resolve(String.valueOf(taskId));
    }

    public static Path outputDir(String uploadTempDir, Long taskId) {
        return taskHome(uploadTempDir, taskId).resolve(OUTPUT_DIR);
    }

    public static final String INPUT_DIR = "input";

    /** multi_band / RGB 主影像：{taskId}/image.tif */
    public static Path mergedImagePath(String uploadTempDir, Long taskId) {
        return taskHome(uploadTempDir, taskId).resolve("image.tif");
    }

    /** single_band 波段：{taskId}/input/{fileRole}.tif，如 image_r.tif */
    public static Path inputBandPath(String uploadTempDir, Long taskId, String fileRole) {
        String role = StringUtils.hasText(fileRole) ? fileRole.trim() : "image";
        String fileName = role.startsWith("image") ? role + ".tif" : role + ".tif";
        return taskHome(uploadTempDir, taskId).resolve(INPUT_DIR).resolve(fileName);
    }

    public static Path inputDir(String uploadTempDir, Long taskId) {
        return taskHome(uploadTempDir, taskId).resolve(INPUT_DIR);
    }

    public static String sanitizeArtifactName(String artifactName) {
        if (!StringUtils.hasText(artifactName)) {
            throw new BusinessException(400, "产物名称不能为空");
        }
        if (artifactName.chars().anyMatch(Character::isISOControl)) {
            throw new BusinessException(400, "非法产物名称");
        }
        String name = artifactName.trim();
        if (name.contains("/") || name.contains("\\") || name.contains("..")
                || name.isEmpty()) {
            throw new BusinessException(400, "非法产物名称");
        }
        if (!ALLOWED_ARTIFACTS.contains(name)) {
            throw new BusinessException(400, "不支持的产物类型: " + artifactName);
        }
        return name;
    }

    public static Path requireExistingFile(Path file, String label) {
        if (file == null || !Files.isRegularFile(file)) {
            throw new BusinessException(404, "暂无可下载的" + label);
        }
        return file;
    }

    public static Path resolveOutputFile(String uploadTempDir, Long taskId, String fileName) {
        return outputDir(uploadTempDir, taskId).resolve(fileName);
    }

    /** 优先 preview，其次 overlay。 */
    public static Path resolvePreviewOrOverlay(String uploadTempDir, Long taskId) {
        Path preview = resolveOutputFile(uploadTempDir, taskId, DEFAULT_PREVIEW);
        if (Files.isRegularFile(preview)) {
            return preview;
        }
        return resolveOutputFile(uploadTempDir, taskId, FALLBACK_OVERLAY);
    }
}
