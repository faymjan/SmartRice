package com.smartrice.gis.service.busi;

import lombok.extern.slf4j.Slf4j;
import org.springframework.util.StringUtils;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.stream.Stream;

/**
 * busi 任务共享盘目录清理：{@code uploadTempDir/{taskId}/}（含 output/chunks 等）。
 * Best-effort：失败只记日志，不抛异常。
 */
@Slf4j
public final class BusiPrescriptionTaskLocalCleanupHelper {

    private BusiPrescriptionTaskLocalCleanupHelper() {
    }

    public static CleanupSummary deleteTaskHome(String uploadTempDir, Long taskId) {
        CleanupSummary summary = new CleanupSummary();
        if (!StringUtils.hasText(uploadTempDir) || taskId == null) {
            summary.skipped = "invalid_args";
            return summary;
        }
        Path root;
        Path home;
        try {
            root = Paths.get(uploadTempDir).toAbsolutePath().normalize();
            home = BusiPrescriptionArtifactPaths.taskHome(uploadTempDir, taskId).toAbsolutePath().normalize();
        } catch (Exception e) {
            summary.skipped = "resolve_failed";
            log.warn("operation=BUSI_TASK_DIR_RESOLVE outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
            return summary;
        }
        if (!isUnderRoot(root, home)) {
            summary.skipped = "path_escape";
            log.warn("operation=BUSI_TASK_DIR_DELETE outcome=PATH_ESCAPE_REJECTED taskId={}", taskId);
            return summary;
        }
        summary.targetHome = home.toString();
        if (!Files.isDirectory(home)) {
            summary.skipped = "not_found";
            log.info("operation=BUSI_TASK_DIR_DELETE outcome=NOT_FOUND taskId={}", taskId);
            return summary;
        }

        deleteTreeOnce(home, taskId, summary);
        // GeoServer / 杀毒软件偶发占锁：短暂等待后再试一次
        if (Files.exists(home) && summary.hasFailures()) {
            try {
                Thread.sleep(400L);
            } catch (InterruptedException ie) {
                Thread.currentThread().interrupt();
            }
            log.info("operation=BUSI_TASK_DIR_DELETE outcome=RETRY taskId={}", taskId);
            deleteTreeOnce(home, taskId, summary);
        }

        if (Files.exists(home)) {
            log.warn("operation=BUSI_TASK_DIR_DELETE outcome=INCOMPLETE taskId={} failedCount={}",
                    taskId, summary.failedPaths.size());
        } else {
            log.info("operation=BUSI_TASK_DIR_DELETE outcome=SUCCEEDED taskId={} deletedCount={}",
                    taskId, summary.deletedPaths.size());
        }
        return summary;
    }

    private static void deleteTreeOnce(Path home, Long taskId, CleanupSummary summary) {
        try (Stream<Path> stream = Files.walk(home)) {
            List<Path> walked = stream.sorted(Comparator.reverseOrder()).toList();
            for (Path path : walked) {
                try {
                    if (Files.deleteIfExists(path)) {
                        summary.deletedPaths.add(path.toString());
                        summary.failedPaths.remove(path.toString());
                    }
                } catch (IOException e) {
                    if (!summary.failedPaths.contains(path.toString())) {
                        summary.failedPaths.add(path.toString());
                    }
                    log.warn("operation=BUSI_TASK_FILE_DELETE outcome=FAILED taskId={} errorClass={}",
                            taskId, e.getClass().getSimpleName());
                }
            }
        } catch (IOException e) {
            if (!summary.failedPaths.contains(home.toString())) {
                summary.failedPaths.add(home.toString());
            }
            log.warn("operation=BUSI_TASK_DIR_WALK outcome=FAILED taskId={} errorClass={}",
                    taskId, e.getClass().getSimpleName());
        }
    }

    /** Windows 下 Path.startsWith 对盘符大小写敏感时的兜底。 */
    public static boolean isUnderRoot(Path root, Path home) {
        if (root == null || home == null) {
            return false;
        }
        if (home.startsWith(root)) {
            return true;
        }
        String rootText = root.toString().replace('\\', '/').toLowerCase(Locale.ROOT);
        String homeText = home.toString().replace('\\', '/').toLowerCase(Locale.ROOT);
        if (!rootText.endsWith("/")) {
            rootText = rootText + "/";
        }
        return homeText.equals(rootText.substring(0, rootText.length() - 1))
                || homeText.startsWith(rootText);
    }

    public static final class CleanupSummary {
        public final List<String> deletedPaths = new ArrayList<>();
        public final List<String> failedPaths = new ArrayList<>();
        public String skipped;
        public String targetHome;

        public boolean hasFailures() {
            return !failedPaths.isEmpty();
        }
    }
}
