package com.smartrice.gis;

import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SecurityBoundarySourceContractTest {

    private static final Pattern LOG_STATEMENT = Pattern.compile(
            "log\\.(?:error|warn|info|debug|trace)\\((.*?)\\);", Pattern.DOTALL);
    private static final Pattern RAW_THROWABLE_ARGUMENT = Pattern.compile(
            ",\\s*(?:e|ex|exception|cause|throwable|recoveryError)\\s*\\)\\s*$");
    private static final Pattern RAW_THROWABLE_TEXT = Pattern.compile(
            "\\b(?:e|ex|exception|cause|throwable|recoveryError)\\.(?:getMessage|toString)\\(\\)");
    private static final Pattern RAW_DOWNSTREAM_TEXT = Pattern.compile(
            "(?:getResponseBodyAsString\\(\\)|\\bresp\\.get\\(\\\"(?:msg|message|error)\\\"\\))");
    private static final Pattern SENSITIVE_LOG_FIELD = Pattern.compile(
            "\\b(?:body|payload|token|password|secret|path|home|key)=\\{\\}");

    private static Path repositoryRoot() {
        Path cwd = Path.of("").toAbsolutePath().normalize();
        Path candidate = cwd;
        while (candidate != null) {
            if (Files.isRegularFile(candidate.resolve("docker-compose.production.yml"))) {
                return candidate;
            }
            candidate = candidate.getParent();
        }
        throw new IllegalStateException("Cannot locate repository root from " + cwd);
    }

    private static String read(String relative) throws Exception {
        return Files.readString(repositoryRoot().resolve(relative), StandardCharsets.UTF_8);
    }

    private static String readJavaTree(String relative) throws Exception {
        Path root = repositoryRoot().resolve(relative);
        StringBuilder source = new StringBuilder();
        try (var paths = Files.walk(root)) {
            for (Path path : paths.filter(Files::isRegularFile)
                    .filter(candidate -> candidate.toString().endsWith(".java"))
                    .toList()) {
                source.append(Files.readString(path, StandardCharsets.UTF_8));
            }
        }
        return source.toString();
    }

    @Test
    void credentialsAreNeverAcceptedFromQueryString() throws Exception {
        String auth = read("server/smart-rice-system/src/main/java/com/smartrice/gis/common/security/AuthChainInterceptor.java");
        String taskController = read("server/smart-rice-business/src/main/java/com/smartrice/gis/web/business/busi/BusiPrescriptionTaskController.java");
        String artifactService = read("server/smart-rice-business/src/main/java/com/smartrice/gis/service/busi/impl/BusiPrescriptionArtifactServiceImpl.java");
        String config = read("server/smart-rice-server/src/main/resources/application.yml");
        assertFalse(auth.contains("getParameter(\"satoken\")"));
        assertTrue(auth.contains("getHeader(\"Authorization\")"));
        assertTrue(auth.contains("StpUtil.setTokenValueToStorage(token)"));
        assertTrue(auth.contains("StpUtil.checkLogin()"));
        assertFalse(taskController.contains("@RequestParam(\"token\")"));
        assertFalse(artifactService.contains("?token="));
        assertFalse(artifactService.contains("fileToken"));
        assertTrue(config.contains("is-log: false"));
        assertFalse(config.contains("is-log: true"));
    }

    @Test
    void localAndProductionSessionIsolationAreExplicit() throws Exception {
        String launcher = read("SMART_RICE_START_LOCAL_SECURE.ps1");
        String compose = read("docker-compose.production.yml");
        String config = read("server/smart-rice-server/src/main/resources/application.yml");
        assertTrue(launcher.contains("SMART_RICE_REDIS_KEY_NAMESPACE"));
        assertTrue(launcher.contains("SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS"));
        assertTrue(launcher.contains("SMART_RICE_LOCAL_SESSION_ACTIVE_TIMEOUT_SECONDS"));
        assertTrue(launcher.contains("SMART_RICE_QA_SESSION_ACTIVE_TIMEOUT_SECONDS"));
        assertTrue(compose.contains("SMART_RICE_REDIS_KEY_NAMESPACE: \"prod\""));
        assertTrue(compose.contains("SMART_RICE_SESSION_TIMEOUT_SECONDS:?set production absolute timeout"));
        assertTrue(compose.contains("SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS:?set production inactivity timeout"));
        assertTrue(config.contains("SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS}"));
        assertFalse(config.contains("active-timeout: -1"));
        assertFalse(config.contains("SMART_RICE_SESSION_ACTIVE_TIMEOUT_SECONDS:28800"));
    }

    @Test
    void acceptedBackgroundAlgorithmWorkDoesNotDependOnRequestSessionState() throws Exception {
        String algorithm = readJavaTree("server/smart-rice-business/src/main/java/com/smartrice/gis/algorithm");
        String schedulers = readJavaTree("server/smart-rice-business/src/main/java/com/smartrice/gis/schedule");
        String archiveWorker = read("server/smart-rice-business/src/main/java/com/smartrice/gis/service/impl/PrescriptionArchiveTaskServiceImpl.java");
        for (String executionPath : new String[]{algorithm, schedulers, archiveWorker}) {
            assertFalse(executionPath.contains("StpUtil"));
            assertFalse(executionPath.contains("SaHolder"));
            assertFalse(executionPath.contains("SaToken"));
        }
    }

    @Test
    void knownManualHttpBoundariesDoNotReflectInternalExceptionDetails() throws Exception {
        String taskController = read("server/smart-rice-business/src/main/java/com/smartrice/gis/web/business/busi/BusiPrescriptionTaskController.java");
        String rustFsController = read("server/smart-rice-system/src/main/java/com/smartrice/gis/web/system/RustFsController.java");
        assertFalse(taskController.contains("读取输入影像失败：\" + e.getMessage()"));
        assertFalse(rustFsController.contains("resolveMessage("));
        assertTrue(taskController.contains("status >= 500 ? \"服务器内部错误\""));
    }

    @Test
    void applicationLogsNeverRenderRawThrowableMessagesOrStackTraces() throws Exception {
        Path server = repositoryRoot().resolve("server");
        try (var paths = Files.walk(server)) {
            for (Path path : paths.filter(Files::isRegularFile)
                    .filter(candidate -> candidate.toString().replace('\\', '/').contains("src/main/java"))
                    .filter(candidate -> candidate.toString().endsWith(".java"))
                    .toList()) {
                String source = Files.readString(path, StandardCharsets.UTF_8);
                Matcher matcher = LOG_STATEMENT.matcher(source);
                while (matcher.find()) {
                    String statement = matcher.group(1);
                    assertFalse(statement.contains("getMessage()"),
                            () -> "Raw exception message logging in " + path);
                    assertFalse(RAW_THROWABLE_TEXT.matcher(statement).find(),
                            () -> "Raw throwable text logging in " + path);
                    assertFalse(RAW_THROWABLE_ARGUMENT.matcher(statement).find(),
                            () -> "Raw throwable logging in " + path);
                    assertFalse(RAW_DOWNSTREAM_TEXT.matcher(statement).find(),
                            () -> "Raw downstream response logging in " + path);
                    assertFalse(SENSITIVE_LOG_FIELD.matcher(statement).find(),
                            () -> "Potentially sensitive structured field logging in " + path);
                }
                assertFalse(source.contains("printStackTrace("),
                        () -> "printStackTrace logging in " + path);
            }
        }
    }
}
