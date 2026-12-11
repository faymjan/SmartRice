package com.smartrice.gis.config;

import com.smartrice.gis.utils.RsaUtils;
import jakarta.annotation.PostConstruct;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

/** Fail-closed validation for the environment-specific RSA login key pair. */
@Component
public class RsaKeyConfigurationValidator {

    @Value("${security.rsa.public-key:}")
    private String publicKey;

    @Value("${security.rsa.private-key:}")
    private String privateKey;

    @PostConstruct
    void validate() {
        RsaUtils.validateKeyPair(publicKey, privateKey);
    }
}
