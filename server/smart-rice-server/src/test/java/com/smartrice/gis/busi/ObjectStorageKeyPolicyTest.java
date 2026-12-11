package com.smartrice.gis.busi;

import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.service.impl.ObjectStorageKeyPolicy;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ObjectStorageKeyPolicyTest {

    @Test
    void acceptsBusinessKeysAndNestedFolderPrefixes() {
        assertEquals("prescription/44/dji.zip",
                ObjectStorageKeyPolicy.normalizeObjectName(" prescription/44/dji.zip "));
        assertEquals("prescription/44/", ObjectStorageKeyPolicy.normalizeFolderPrefix("prescription/44///"));
    }

    @Test
    void rejectsAbsoluteTraversalBackslashEmptyAndControlSegments() {
        for (String key : new String[]{
                null, "", "/admin/secret", "../secret", "a/../secret", "a/./secret",
                "a//secret", "a\\secret", "a/secret/", "a/\u0000secret",
                "C:/admin/secret", "C:\\admin\\secret", "//server/share/secret"
        }) {
            assertThrows(BusinessException.class, () -> ObjectStorageKeyPolicy.normalizeObjectName(key), key);
        }
    }

    @Test
    void rejectsEncodedAndDoubleEncodedArchiveTraversal() {
        for (String key : new String[]{
                "%2e%2e/secret", "safe/%2E%2E/secret", "%252e%252e/secret",
                "safe%2f..%2fsecret", "safe%255c..%255csecret", "%00secret"
        }) {
            assertThrows(BusinessException.class, () -> ObjectStorageKeyPolicy.normalizeObjectName(key), key);
        }
    }

    @Test
    void rejectsOversizedUtf8Key() {
        assertThrows(BusinessException.class,
                () -> ObjectStorageKeyPolicy.normalizeObjectName("测".repeat(342)));
    }
}
