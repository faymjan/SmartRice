package com.smartrice.gis.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import jakarta.annotation.PostConstruct;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Service;
import software.amazon.awssdk.core.sync.RequestBody;
import software.amazon.awssdk.services.s3.S3Client;
import software.amazon.awssdk.services.s3.model.*;

import java.io.IOException;
import java.net.URI;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.*;

/** Opt-in local-only delivery/bootstrap. Production Caddy and bucket policy are unchanged. */
@Service
@ConditionalOnProperty(name = "SMART_RICE_LOCAL_PADDY_JPG_ENABLED", havingValue = "true")
public class LocalPaddyJpgService {
    private static final Logger log = LoggerFactory.getLogger(LocalPaddyJpgService.class);
    private final S3Client s3;
    private final ObjectMapper json;
    private final String bucket;
    private final String endpoint;
    private final String sourceRoot;
    private Map<String, Asset> assets = Map.of();

    public LocalPaddyJpgService(S3Client s3, ObjectMapper json,
            @Value("${rust-fs.client.bucket-name}") String bucket,
            @Value("${rust-fs.client.endpoint}") String endpoint,
            @Value("${SMART_RICE_LOCAL_PADDY_JPG_SOURCE_ROOT:}") String sourceRoot) {
        this.s3 = s3; this.json = json; this.bucket = bucket; this.endpoint = endpoint; this.sourceRoot = sourceRoot;
    }

    @PostConstruct
    public void initialize() throws IOException {
        URI uri = URI.create(endpoint);
        if (!Set.of("127.0.0.1", "localhost", "[::1]").contains(uri.getHost())
                || !"http".equals(uri.getScheme()) || uri.getUserInfo() != null
                || !bucket.matches("^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")) {
            throw new IllegalStateException("Local JPG bootstrap requires an explicit loopback object store and valid bucket");
        }
        try (var input = new ClassPathResource("paddy-condition/preview-manifest.json").getInputStream()) {
            assets = parseManifest(json.readTree(input));
        }
        ensureObjects();
    }

    void ensureObjects() throws IOException {
        // Never create a bucket, change its policy, enumerate unrelated objects or delete anything.
        s3.headBucket(HeadBucketRequest.builder().bucket(bucket).build());
        Map<Asset, byte[]> missing = new LinkedHashMap<>();
        for (Asset asset : assets.values()) {
            try { readVerified(asset); }
            catch (S3Exception exception) {
                if (exception.statusCode() != 404) throw new IllegalStateException("Local JPG object verification failed: " + asset.key());
                if (sourceRoot.isBlank()) throw new IllegalStateException("Missing local JPG seed configuration for " + asset.key());
                Path root = Path.of(sourceRoot).toAbsolutePath().normalize();
                Path source = root.resolve(asset.key()).normalize();
                if (!source.startsWith(root) || !Files.isRegularFile(source) || Files.size(source) != asset.bytes()) {
                    throw new IllegalStateException("Missing or invalid local JPG seed; run initialize-local-paddy-jpg-seed.ps1: " + asset.key());
                }
                byte[] bytes = Files.readAllBytes(source);
                verify(asset, bytes);
                missing.put(asset, bytes);
            }
        }
        // Validate every missing source before the first write. Conditional PUT prevents races/overwrites.
        for (var entry : missing.entrySet()) {
            Asset asset = entry.getKey();
            try {
                s3.putObject(PutObjectRequest.builder().bucket(bucket).key(asset.key())
                        .contentType("image/jpeg").metadata(Map.of("sha256", asset.sha256()))
                        .overrideConfiguration(b -> b.putHeader("If-None-Match", "*"))
                        .build(), RequestBody.fromBytes(entry.getValue()));
            } catch (S3Exception exception) {
                if (exception.statusCode() != 412) throw new IllegalStateException("Local JPG conditional import failed: " + asset.key());
            }
            readVerified(asset);
        }
        log.info("LOCAL_PADDY_JPG_OBJECT_STORAGE_GATE=PASS bucket={} expected={} missingBefore={} overwrite=NEVER",
                bucket, assets.size(), missing.size());
    }

    public byte[] get(String requestedBucket, String key) {
        Asset asset = assets.get(key);
        if (!bucket.equals(requestedBucket) || asset == null) throw new BusinessException(404, "JPG asset not found");
        try { return readVerified(asset); }
        catch (RuntimeException exception) { throw new BusinessException(503, "Verified JPG unavailable"); }
    }

    private byte[] readVerified(Asset asset) {
        var request = GetObjectRequest.builder().bucket(bucket).key(asset.key()).build();
        // A byte range bounds memory even if an existing object was replaced with unexpected content.
        var object = s3.getObjectAsBytes(request.toBuilder().range("bytes=0-" + asset.bytes()).build());
        byte[] bytes = object.asByteArray();
        verify(asset, bytes);
        return bytes;
    }

    static void verify(Asset asset, byte[] bytes) {
        try {
            String hash = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
            if (bytes.length != asset.bytes() || !hash.equals(asset.sha256())) {
                throw new IllegalStateException("JPG integrity mismatch; existing object was not overwritten: " + asset.key());
            }
        } catch (java.security.NoSuchAlgorithmException impossible) { throw new IllegalStateException(impossible); }
    }

    static Map<String, Asset> parseManifest(JsonNode manifest) {
        if (!"FULL_AREA_PADDY_CONDITION_PREVIEW_V1".equals(manifest.path("contract").asText())
                || manifest.path("assets").size() != 16) throw new IllegalStateException("Invalid JPG manifest");
        Map<String, Asset> result = new LinkedHashMap<>();
        Map<Integer, Integer> years = new HashMap<>();
        for (JsonNode row : manifest.path("assets")) {
            int year = row.path("year").asInt();
            String semantic = row.path("semanticKey").asText();
            if (!semantic.matches("^[A-Za-z][A-Za-z0-9]*$")) throw new IllegalStateException("Invalid JPG semantic key");
            years.merge(year, 1, Integer::sum);
            for (String kind : List.of("preview", "authoritative")) {
                boolean preview = kind.equals("preview");
                String hash = row.path(preview ? "displayChecksumSha256" : "checksumSha256").asText();
                long size = row.path(preview ? "displayBytes" : "authoritativeBytes").asLong();
                String key = row.path(preview ? "displayObjectKey" : "authoritativeObjectKey").asText();
                String expected = "paddy-condition/" + kind + "/" + year + "/" + semantic + "/" + hash + ".jpg";
                if (!hash.matches("^[a-f0-9]{64}$") || size <= 0 || size > 64 * 1024 * 1024
                        || !key.equals(expected) || result.putIfAbsent(key, new Asset(key, size, hash)) != null) {
                    throw new IllegalStateException("Invalid JPG object identity");
                }
            }
        }
        if (!years.equals(Map.of(2024, 6, 2025, 4, 2026, 6))) throw new IllegalStateException("Invalid JPG years");
        return Collections.unmodifiableMap(result);
    }

    record Asset(String key, long bytes, String sha256) {}
}
