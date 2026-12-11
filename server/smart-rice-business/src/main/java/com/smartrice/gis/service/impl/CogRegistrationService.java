package com.smartrice.gis.service.impl;

import com.smartrice.gis.config.PrescriptionAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import org.springframework.web.reactive.function.client.WebClient;

import java.time.Duration;
import java.util.Map;
import java.util.concurrent.locks.ReentrantLock;

/**
 * Same ENSURE_COG entry for scheduler and chunk completion. A separately
 * committed claim prevents lost accepted identities from causing resubmission.
 */
@Slf4j
@Service
public class CogRegistrationService {
    public enum Outcome { SUBMITTED, REUSED, WAITING_FOR_COMMITTED_IMAGE, SOURCE_MISSING, TASK_MISSING }
    private static final ReentrantLock[] STRIPES = new ReentrantLock[256];
    static {
        for (int index = 0; index < STRIPES.length; index++) STRIPES[index] = new ReentrantLock();
    }

    @Resource private CogRegistrationLedger ledger;
    @Resource private PrescriptionAlgorithmConfig config;
    @Resource(name = "prescriptionRgbWebClient") private WebClient cogWebClient;

    public Outcome ensure(Long taskId) {
        if (taskId == null) return Outcome.TASK_MISSING;
        ReentrantLock stripe = STRIPES[Math.floorMod(taskId.hashCode(), STRIPES.length)];
        stripe.lock();
        try {
            CogRegistrationLedger.Reservation claim = ledger.reserve(taskId);
            Outcome outcome = Outcome.valueOf(claim.outcome().name());
            if (outcome != Outcome.SUBMITTED) {
                log.info("operation=ENSURE_COG outcome={} taskId={} fileRole=image cogPurpose=INPUT_COG",
                        outcome, taskId);
                return outcome;
            }
            // reserve() has committed before any possible Python acceptance.
            try {
                String cogTaskId = callPythonConvert(claim.sourcePath(), claim.outputPath());
                if (!ledger.confirm(claim, cogTaskId)) {
                    throw new IllegalStateException("COG accepted identity no longer matches durable claim.");
                }
                return Outcome.SUBMITTED;
            } catch (RuntimeException error) {
                // HTTP timeout can occur after Python accepted; never immediately resubmit.
                ledger.markIndeterminate(claim, error.getClass().getSimpleName());
                throw error;
            }
        } finally {
            stripe.unlock();
        }
    }

    private String callPythonConvert(String source, String output) {
        Map<String, Object> body = Map.of("input_path", source, "output_path", output);
        Map<String, Object> response = cogWebClient.post().uri("/cog/convert")
                .contentType(MediaType.APPLICATION_JSON).bodyValue(body).retrieve()
                .bodyToMono(new ParameterizedTypeReference<Map<String, Object>>() {})
                .block(Duration.ofMillis(Math.max(30_000L, config.getReadTimeoutMs())));
        Object data = response == null ? null : response.get("data");
        String taskId = data instanceof Map<?, ?> map && map.get("cog_task_id") != null
                ? String.valueOf(map.get("cog_task_id")) : null;
        if (!StringUtils.hasText(taskId)) throw new BusinessException(502, "COG 转换提交缺少任务身份");
        return taskId;
    }
}
