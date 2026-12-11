package com.smartrice.gis.service.impl;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.constants.RedisKeys;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.models.domain.PrescriptionChunkUploadSession;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import java.util.concurrent.TimeUnit;

/**
 * RGB 本地分片上传会话存储（Redis），与 MinIO 无关。
 */
@Slf4j
@Component
public class PrescriptionChunkUploadSessionStore {

    private static final String STATUS_INITIATED = "initiated";
    private static final String STATUS_UPLOADING = "uploading";
    private static final String STATUS_COMPLETED = "completed";
    private static final String STATUS_ABORTED = "aborted";

    @Resource
    private StringRedisTemplate stringRedisTemplate;

    @Resource
    private ObjectMapper objectMapper;

    public void save(PrescriptionChunkUploadSession session, long ttlSeconds) {
        try {
            String json = objectMapper.writeValueAsString(session);
            String sessionKey = RedisKeys.PRESCRIPTION_UPLOAD_SESSION_PREFIX + session.getUploadSessionId();
            stringRedisTemplate.opsForValue().set(sessionKey, json, ttlSeconds, TimeUnit.SECONDS);
            String taskKey = taskActiveKey(session.getTaskId(), session.getFileRole());
            stringRedisTemplate.opsForValue().set(taskKey, String.valueOf(session.getUploadSessionId()), ttlSeconds, TimeUnit.SECONDS);
        } catch (JsonProcessingException e) {
            throw new BusinessException(500, "保存上传会话失败");
        }
    }

    public PrescriptionChunkUploadSession requireSession(Long uploadSessionId) {
        String sessionKey = RedisKeys.PRESCRIPTION_UPLOAD_SESSION_PREFIX + uploadSessionId;
        String json = stringRedisTemplate.opsForValue().get(sessionKey);
        if (!StringUtils.hasText(json)) {
            throw new BusinessException(404, "上传会话不存在或已过期");
        }
        try {
            return objectMapper.readValue(json, PrescriptionChunkUploadSession.class);
        } catch (JsonProcessingException e) {
            throw new BusinessException(500, "解析上传会话失败");
        }
    }

    public PrescriptionChunkUploadSession findActiveByTaskId(Long taskId) {
        return findActiveByTaskId(taskId, "image");
    }

    public PrescriptionChunkUploadSession findActiveByTaskId(Long taskId, String fileRole) {
        String taskKey = taskActiveKey(taskId, fileRole);
        String sessionIdText = stringRedisTemplate.opsForValue().get(taskKey);
        if (!StringUtils.hasText(sessionIdText)) {
            return null;
        }
        try {
            Long sessionId = Long.valueOf(sessionIdText);
            PrescriptionChunkUploadSession session = requireSession(sessionId);
            if (STATUS_COMPLETED.equals(session.getStatus()) || STATUS_ABORTED.equals(session.getStatus())) {
                return null;
            }
            return session;
        } catch (NumberFormatException e) {
            return null;
        } catch (BusinessException e) {
            if (e.getCode() != null && e.getCode() == 404) {
                return null;
            }
            throw e;
        }
    }

    public void updateStatus(PrescriptionChunkUploadSession session, String status, long ttlSeconds) {
        session.setStatus(status);
        save(session, ttlSeconds);
    }

    public void remove(PrescriptionChunkUploadSession session) {
        stringRedisTemplate.delete(RedisKeys.PRESCRIPTION_UPLOAD_SESSION_PREFIX + session.getUploadSessionId());
        stringRedisTemplate.delete(taskActiveKey(session.getTaskId(), session.getFileRole()));
    }

    private static String taskActiveKey(Long taskId, String fileRole) {
        String role = StringUtils.hasText(fileRole) ? fileRole.trim() : "image";
        return RedisKeys.PRESCRIPTION_UPLOAD_TASK_PREFIX + taskId + ":" + role;
    }

    public static boolean isActive(String status) {
        return STATUS_INITIATED.equals(status) || STATUS_UPLOADING.equals(status);
    }

    public static String initiatedStatus() {
        return STATUS_INITIATED;
    }

    public static String uploadingStatus() {
        return STATUS_UPLOADING;
    }

    public static String completedStatus() {
        return STATUS_COMPLETED;
    }

    public static String abortedStatus() {
        return STATUS_ABORTED;
    }
}
