package com.smartrice.gis.constants;

import java.util.Locale;
import java.util.regex.Pattern;

public final class RedisKeys {
    private RedisKeys() {}

    private static final Pattern SAFE_NAMESPACE = Pattern.compile("[a-z0-9][a-z0-9_-]{0,31}");
    private static final String KEY_NAMESPACE = normalizeNamespace(
            System.getenv("SMART_RICE_REDIS_KEY_NAMESPACE"));

    // Auth/session state must never collide across local, QA, and production.
    public static final String USER_LOGIN_TOKEN_PREFIX = prefix("user:login:token:");
    public static final String USER_ROLE_CACHE_PREFIX = prefix("user:role:");
    public static final String JWT_EXPIRE_LIST_PREFIX = prefix("jwt:expirelist:");
    public static final String EMAIL_CODE_PREFIX = prefix("email:code:");
    public static final String EMAIL_RATE_LIMIT_PREFIX = prefix("email:rate:limit:");
    public static final String API_RATE_LIMIT_PREFIX = prefix("api:rate:limit:");

    /** 处方 RGB 本地分片上传会话 */
    public static final String PRESCRIPTION_UPLOAD_SESSION_PREFIX = prefix("prescription:upload:session:");
    public static final String PRESCRIPTION_UPLOAD_TASK_PREFIX = prefix("prescription:upload:task:");

    /** 算法进度事件频道（Python Pub → Java Sub → SSE）— 方案 A：pubsub 后缀 */
    public static final String ALGORITHM_PROGRESS_CHANNEL = "smart-rice:algorithm:events:pubsub";

    /** 算法命令 Stream（Java → Python） */
    public static final String ALGORITHM_COMMANDS_STREAM = "smart-rice:algorithm:commands";

    /** 算法事件 Stream（Python → Java，可回放） */
    public static final String ALGORITHM_EVENTS_STREAM = "smart-rice:algorithm:events";

    /** 命令消费者组（Python） */
    public static final String ALGORITHM_COMMANDS_GROUP = "cg:algorithm-python";

    /** 事件消费者组（Java） */
    public static final String ALGORITHM_EVENTS_GROUP = "cg:algorithm-java";

    // 项目浏览量统计（Redis 缓冲）
    public static final String PROJECT_VIEW_LOCK_PREFIX = prefix("project:view:lock:");   // {projectId}:{visitorKey}
    public static final String PROJECT_VIEW_COUNT_PREFIX = prefix("project:view:count:"); // {projectId}
    public static final long PROJECT_VIEW_DEDUP_SECONDS = 60L * 10; // 10 分钟

    // 过期时间（秒）
    public static final long EMAIL_CODE_EXPIRE_SECONDS = 60L * 5;       // 5 分钟
    public static final long USER_LOGIN_EXPIRE_SECONDS = 60L * 60;      // 1 小时
    public static final long USER_ROLE_CACHE_EXPIRE_SECONDS = 60L * 10; // 10 分钟
    public static final long USER_ROLE_EMPTY_CACHE_EXPIRE_SECONDS = 60L; // 1 分钟（防缓存穿透）
    public static final String TOKEN_BLACKLIST_REASON_STATUS_CHANGED = "status_changed";
    public static final int EMAIL_SEND_LIMIT_PER_24H = 8;               // 24 小时内 8 次

    static String normalizeNamespace(String configured) {
        String value = configured == null ? "local" : configured.trim().toLowerCase(Locale.ROOT);
        if (!SAFE_NAMESPACE.matcher(value).matches()) {
            throw new IllegalStateException(
                    "SMART_RICE_REDIS_KEY_NAMESPACE must match " + SAFE_NAMESPACE.pattern());
        }
        return value;
    }

    static String namespacedPrefix(String namespace, String suffix) {
        return normalizeNamespace(namespace) + ":" + suffix;
    }

    private static String prefix(String suffix) {
        return KEY_NAMESPACE + ":" + suffix;
    }
}
