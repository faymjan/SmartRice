package com.smartrice.gis.utils;

import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.PrivateKey;
import java.security.PublicKey;
import java.security.interfaces.RSAPrivateCrtKey;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;
import java.security.spec.PKCS8EncodedKeySpec;
import java.security.spec.X509EncodedKeySpec;
import java.util.Base64;

import javax.crypto.Cipher;

/**
 * RSA 解密工具（前端公钥加密，后端私钥解密）
 */
public final class RsaUtils {
    private static final int MINIMUM_RSA_BITS = 2048;

    private RsaUtils() {}

    public static void validateKeyPair(String publicKeyPem, String privateKeyPem) {
        try {
            RSAPublicKey publicKey = (RSAPublicKey) loadX509PublicKey(publicKeyPem);
            RSAPrivateKey privateKey = (RSAPrivateKey) loadPkcs8PrivateKey(privateKeyPem);
            if (publicKey.getModulus().bitLength() < MINIMUM_RSA_BITS) {
                throw new IllegalArgumentException("RSA key size must be at least 2048 bits");
            }
            if (!publicKey.getModulus().equals(privateKey.getModulus())) {
                throw new IllegalArgumentException("RSA public/private key pair does not match");
            }
            if (privateKey instanceof RSAPrivateCrtKey crtKey
                    && !publicKey.getPublicExponent().equals(crtKey.getPublicExponent())) {
                throw new IllegalArgumentException("RSA public/private key pair does not match");
            }
        } catch (IllegalArgumentException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalArgumentException("RSA key configuration is missing or malformed", e);
        }
    }

    /**
     * 使用 PKCS#8 私钥解密（cipherText 为 base64）
     */
    public static String decryptBase64WithPkcs8PrivateKey(String base64CipherText, String base64Pkcs8PrivateKey) {
        try {
            PrivateKey privateKey = loadPkcs8PrivateKey(base64Pkcs8PrivateKey);
            byte[] cipherBytes = Base64.getDecoder().decode(base64CipherText);
            Cipher cipher = Cipher.getInstance("RSA/ECB/PKCS1Padding");
            cipher.init(Cipher.DECRYPT_MODE, privateKey);
            byte[] plainBytes = cipher.doFinal(cipherBytes);
            return new String(plainBytes, StandardCharsets.UTF_8);
        } catch (Exception e) {
            throw new IllegalArgumentException("RSA decrypt failed", e);
        }
    }

    private static PrivateKey loadPkcs8PrivateKey(String base64Pkcs8PrivateKey) throws Exception {
        if (base64Pkcs8PrivateKey == null || base64Pkcs8PrivateKey.isBlank()) {
            throw new IllegalArgumentException("RSA private key is not configured");
        }
        String key = base64Pkcs8PrivateKey
                .replace("-----BEGIN PRIVATE KEY-----", "")
                .replace("-----END PRIVATE KEY-----", "")
                .replaceAll("\\s", "");
        byte[] keyBytes = Base64.getDecoder().decode(key);
        PKCS8EncodedKeySpec spec = new PKCS8EncodedKeySpec(keyBytes);
        return KeyFactory.getInstance("RSA").generatePrivate(spec);
    }

    private static PublicKey loadX509PublicKey(String publicKeyPem) throws Exception {
        if (publicKeyPem == null || publicKeyPem.isBlank()) {
            throw new IllegalArgumentException("RSA public key is not configured");
        }
        String key = publicKeyPem
                .replace("-----BEGIN PUBLIC KEY-----", "")
                .replace("-----END PUBLIC KEY-----", "")
                .replaceAll("\\s", "");
        byte[] keyBytes = Base64.getDecoder().decode(key);
        return KeyFactory.getInstance("RSA").generatePublic(new X509EncodedKeySpec(keyBytes));
    }
}

