package com.smartrice.gis.constants;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertNotEquals;

class RedisKeysTest {

    @Test
    void namespaceIsNormalizedAndApplied() {
        assertEquals("qa-local", RedisKeys.normalizeNamespace(" QA-LOCAL "));
        assertEquals("qa-local:user:login:token:",
                RedisKeys.namespacedPrefix("qa-local", "user:login:token:"));
    }

    @Test
    void unsafeOrEmptyNamespaceFailsClosed() {
        assertThrows(IllegalStateException.class, () -> RedisKeys.normalizeNamespace(""));
        assertThrows(IllegalStateException.class, () -> RedisKeys.normalizeNamespace("../prod"));
        assertThrows(IllegalStateException.class, () -> RedisKeys.normalizeNamespace("prod:other"));
    }

    @Test
    void localQaAndProductionKeysCannotAlias() {
        String suffix = "user:login:token:42";
        String local = RedisKeys.namespacedPrefix("local", suffix);
        String qa = RedisKeys.namespacedPrefix("qa-local", suffix);
        String prod = RedisKeys.namespacedPrefix("prod", suffix);
        assertNotEquals(local, qa);
        assertNotEquals(local, prod);
        assertNotEquals(qa, prod);
    }
}
