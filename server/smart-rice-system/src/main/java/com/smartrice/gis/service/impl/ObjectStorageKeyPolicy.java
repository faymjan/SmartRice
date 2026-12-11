package com.smartrice.gis.service.impl;

import com.smartrice.gis.exception.BusinessException;

import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.regex.Pattern;

/** Shared fail-closed policy for user-influenced S3 object keys. */
public final class ObjectStorageKeyPolicy {

    private static final int MAX_UTF8_BYTES = 1024;
    private static final Pattern WINDOWS_DRIVE_PATH = Pattern.compile("^[A-Za-z]:[/\\\\].*");

    private ObjectStorageKeyPolicy() {
    }

    public static String normalizeObjectName(String objectName) {
        String key = objectName == null ? "" : objectName.trim();
        if (key.isEmpty() || key.getBytes(StandardCharsets.UTF_8).length > MAX_UTF8_BYTES) {
            throw new BusinessException("invalid object key");
        }
        validateRelativeKey(key);
        String decodedOnce = decodeForValidation(key);
        validateRelativeKey(decodedOnce);
        String decodedTwice = decodeForValidation(decodedOnce);
        validateRelativeKey(decodedTwice);
        return key;
    }

    private static String decodeForValidation(String value) {
        try {
            return URLDecoder.decode(value, StandardCharsets.UTF_8);
        } catch (IllegalArgumentException e) {
            throw new BusinessException("invalid object key");
        }
    }

    private static void validateRelativeKey(String key) {
        if (key.isEmpty() || key.startsWith("/") || key.endsWith("/") || key.indexOf('\\') >= 0
                || WINDOWS_DRIVE_PATH.matcher(key).matches()) {
            throw new BusinessException("invalid object key");
        }
        for (int index = 0; index < key.length(); index++) {
            if (Character.isISOControl(key.charAt(index))) {
                throw new BusinessException("invalid object key");
            }
        }
        String[] segments = key.split("/", -1);
        for (String segment : segments) {
            if (segment.isEmpty() || ".".equals(segment) || "..".equals(segment)) {
                throw new BusinessException("invalid object key");
            }
        }
    }

    public static String normalizeFolderPrefix(String folder) {
        String prefix = folder == null ? "" : folder.trim();
        while (prefix.endsWith("/")) {
            prefix = prefix.substring(0, prefix.length() - 1);
        }
        return normalizeObjectName(prefix) + "/";
    }
}
