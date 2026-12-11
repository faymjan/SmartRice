package com.smartrice.gis;

import cn.hutool.core.util.IdUtil;
import com.smartrice.gis.utils.RsaUtils;
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;

import javax.crypto.Cipher;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyFactory;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.PublicKey;
import java.security.spec.X509EncodedKeySpec;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Base64;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SRCMCSPServerApplicationTests {

    private JdbcTemplate jdbcTemplate;

    @Test
    void contextLoads() {
        assertTrue(true);
    }

    @Test
    public void testRuntimeKeyPairEncryptAndDecrypt() throws Exception {
        KeyPair keyPair = generateKeyPair();
        String publicKeyPem = toPublicPem(keyPair);
        String privateKeyPem = toPrivatePem(keyPair);
        String payload = "rsa-runtime-handshake-fixture";

        RsaUtils.validateKeyPair(publicKeyPem, privateKeyPem);
        String encrypted = encryptByPublicKey(payload, publicKeyPem);
        assertEquals(payload, RsaUtils.decryptBase64WithPkcs8PrivateKey(encrypted, privateKeyPem));
    }

    @Test
    public void testMissingRuntimeKeyFailsClosed() {
        assertThrows(IllegalArgumentException.class, () -> RsaUtils.validateKeyPair("", ""));
    }

    @Test
    public void testMalformedRuntimeKeyFailsClosed() {
        assertThrows(IllegalArgumentException.class,
                () -> RsaUtils.validateKeyPair("not-a-public-key", "not-a-private-key"));
    }

    @Test
    public void testMismatchedRuntimeKeyFailsClosed() throws Exception {
        KeyPair first = generateKeyPair();
        KeyPair second = generateKeyPair();
        assertThrows(IllegalArgumentException.class,
                () -> RsaUtils.validateKeyPair(toPublicPem(first), toPrivatePem(second)));
    }

    /**
     * 使用 RSA 公钥进行加密，生成 base64 密文（与前端提交格式一致）
     */
    private String encryptByPublicKey(String plainText, String publicKeyPem) {
        try {
            String key = publicKeyPem
                    .replace("-----BEGIN PUBLIC KEY-----", "")
                    .replace("-----END PUBLIC KEY-----", "")
                    .replaceAll("\\s", "");
            byte[] keyBytes = Base64.getDecoder().decode(key);
            PublicKey publicKey = KeyFactory.getInstance("RSA")
                    .generatePublic(new X509EncodedKeySpec(keyBytes));
            Cipher cipher = Cipher.getInstance("RSA/ECB/PKCS1Padding");
            cipher.init(Cipher.ENCRYPT_MODE, publicKey);
            byte[] encrypted = cipher.doFinal(plainText.getBytes(StandardCharsets.UTF_8));
            return Base64.getEncoder().encodeToString(encrypted);
        } catch (Exception e) {
            throw new RuntimeException("RSA encrypt failed", e);
        }
    }

    private KeyPair generateKeyPair() throws Exception {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    private String toPublicPem(KeyPair pair) {
        return toPem("PUBLIC KEY", pair.getPublic().getEncoded());
    }

    private String toPrivatePem(KeyPair pair) {
        return toPem("PRIVATE KEY", pair.getPrivate().getEncoded());
    }

    private String toPem(String type, byte[] encoded) {
        String body = Base64.getMimeEncoder(64, new byte[]{'\n'}).encodeToString(encoded);
        return "-----BEGIN " + type + "-----\n" + body + "\n-----END " + type + "-----";
    }

    @Test
    public void testUUId(){
        //利用hutool的生成新的token
        String uuid = IdUtil.simpleUUID();
        System.out.println(uuid);
    }

    @Test
    public void testPoiSearchCommon(){

    }

    /**
     * 导入“土壤养分含量汇总.csv”到 tb_soil_nutrient。
     * 该测试会写入数据库，写入记录使用 remark=UT_CSV_IMPORT 作为标识。
     */
    @Test
    @Disabled("Manual local integration test: imports CSV rows into a database")
    public void testImportSoilNutrientCsv() throws Exception {
        Path csvPath = resolveSoilNutrientCsvPath();
        assertNotNull(csvPath, "CSV 文件不存在，请确认路径: 数据/土壤养分含量汇总.csv");

        List<String> lines = Files.readAllLines(csvPath, StandardCharsets.UTF_8);
        assertTrue(lines.size() > 1, "CSV 文件无数据");

        Long maxId = jdbcTemplate.queryForObject(
                "SELECT COALESCE(MAX(id), 0) FROM public.tb_soil_nutrient",
                Long.class
        );
        long baseId = maxId == null ? 0L : maxId;

        String sql = """
                INSERT INTO public.tb_soil_nutrient (
                  id, raw_no, admin_code_no, longitude, latitude, ph,
                  organic_matter_g_kg, alkali_n_mg_kg, available_k_mg_kg, available_p_mg_kg,
                  total_n_g_kg, total_k_g_kg, total_p_g_kg, tx, ty,
                  create_by, create_time, update_by, update_time, remark
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NOW(), ?, NOW(), ?)
                """;

        List<Object[]> batchArgs = new ArrayList<>();
        for (int i = 1; i < lines.size(); i++) {
            String line = lines.get(i);
            if (line == null || line.isBlank()) {
                continue;
            }
            String[] cols = line.split(",", -1);
            if (cols.length < 14) {
                continue;
            }
            long id = baseId + i;
            batchArgs.add(new Object[]{
                    id,
                    toLong(cols[0]),
                    toStr(cols[1]),
                    toDecimal(cols[2]),
                    toDecimal(cols[3]),
                    toDecimal(cols[4]),
                    toDecimal(cols[5]),
                    toDecimal(cols[6]),
                    toDecimal(cols[7]),
                    toDecimal(cols[8]),
                    toDecimal(cols[9]),
                    toDecimal(cols[10]),
                    toDecimal(cols[11]),
                    toInteger(cols[12]),
                    toInteger(cols[13]),
                    null,
                    null,
                    "UT_CSV_IMPORT"
            });
        }

        int[] result = jdbcTemplate.batchUpdate(sql, batchArgs);
        int inserted = 0;
        for (int r : result) {
            inserted += Math.max(r, 0);
        }

        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(1) FROM public.tb_soil_nutrient WHERE remark = 'UT_CSV_IMPORT'",
                Integer.class
        );
        assertNotNull(count);
        assertTrue(inserted > 0, "应至少插入一条记录");
        assertTrue(count >= inserted, "库中记录数应不少于本次插入数");
    }

    /**
     * 兼容不同启动目录（IDE / Maven / CI）定位 CSV 文件。
     */
    private Path resolveSoilNutrientCsvPath() {
        String fileName = "土壤养分含量汇总.csv";
        Path[] candidates = new Path[]{
                Path.of("数据", fileName),
                Path.of("..", "数据", fileName),
                Path.of("..", "..", "数据", fileName),
                Path.of(System.getProperty("user.dir"), "数据", fileName),
                Path.of(System.getProperty("user.dir"), "..", "数据", fileName),
                Path.of(System.getProperty("user.dir"), "..", "..", "数据", fileName)
        };
        for (Path candidate : candidates) {
            Path normalized = candidate.toAbsolutePath().normalize();
            if (Files.exists(normalized)) {
                return normalized;
            }
        }
        return null;
    }

    private Long toLong(String value) {
        String v = toStr(value);
        return v == null ? null : Long.valueOf(v);
    }

    private Integer toInteger(String value) {
        String v = toStr(value);
        return v == null ? null : Integer.valueOf(v);
    }

    private BigDecimal toDecimal(String value) {
        String v = toStr(value);
        return v == null ? null : new BigDecimal(v);
    }

    private String toStr(String value) {
        if (value == null) {
            return null;
        }
        String v = value.trim();
        return v.isEmpty() ? null : v;
    }

}
