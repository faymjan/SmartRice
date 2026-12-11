package com.smartrice.gis.web.business;

import cn.dev33.satoken.stp.StpUtil;
import com.smartrice.gis.service.LocalPaddyJpgService;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.time.Duration;

/** Normal AuthChainInterceptor applies; only manifest-allowlisted JPGs can be read. */
@RestController
@ConditionalOnProperty(name = "SMART_RICE_LOCAL_PADDY_JPG_ENABLED", havingValue = "true")
public class LocalPaddyJpgController {
    private final LocalPaddyJpgService assets;
    public LocalPaddyJpgController(LocalPaddyJpgService assets) { this.assets = assets; }

    @GetMapping("/paddy-assets/{bucket}/paddy-condition/{kind}/{year}/{semanticKey}/{filename}")
    public ResponseEntity<byte[]> get(@PathVariable String bucket, @PathVariable String kind,
            @PathVariable String year, @PathVariable String semanticKey, @PathVariable String filename) {
        StpUtil.checkLogin();
        byte[] bytes = assets.get(bucket, "paddy-condition/" + kind + "/" + year + "/" + semanticKey + "/" + filename);
        return ResponseEntity.ok().contentType(MediaType.IMAGE_JPEG).contentLength(bytes.length)
                .cacheControl(CacheControl.maxAge(Duration.ofDays(365)).cachePrivate().immutable())
                .header("X-Content-Type-Options", "nosniff")
                .header("Vary", "Authorization, satoken")
                .body(bytes);
    }
}
