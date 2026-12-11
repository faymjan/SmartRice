package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.config.CultivationAlgorithmConfig;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.PlantingPlanMapper;
import com.smartrice.gis.models.domain.TbPlantingPlan;
import com.smartrice.gis.models.dto.SoilFieldCentroidDTO;
import com.smartrice.gis.models.vo.*;
import com.smartrice.gis.service.*;
import com.smartrice.gis.service.impl.PlantingPlanAnalyzeServiceImpl;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.test.util.ReflectionTestUtils;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import java.math.BigDecimal;
import java.util.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class CultivationPerFieldExecutionTest {
    final ObjectMapper json = new ObjectMapper();
    final PlantingPlanService plans = mock(PlantingPlanService.class);
    final PlantingPlanMapper mapper = mock(PlantingPlanMapper.class);
    final CultivationSoilEligibilityService soil = mock(CultivationSoilEligibilityService.class);
    final RustFsObjectService storage = mock(RustFsObjectService.class);
    final FarmScopeService scope = mock(FarmScopeService.class);
    final SpatialServiceAreaService area = mock(SpatialServiceAreaService.class);
    final AtomicInteger submissions = new AtomicInteger();
    final AtomicInteger acceptedSubmissions = new AtomicInteger();
    final AtomicInteger healthChecks = new AtomicInteger();
    final AtomicInteger parentReports = new AtomicInteger();
    final AtomicInteger transientSubmissionFailures = new AtomicInteger();
    final AtomicInteger transientProgressFailures = new AtomicInteger();
    final AtomicInteger transientResultFailures = new AtomicInteger();
    final AtomicInteger transientParentReportFailures = new AtomicInteger();
    final Set<String> runningTasks = new HashSet<>();
    final Set<String> missingTasks = new HashSet<>();
    final Map<String,String> resultFieldIds = new HashMap<>();
    final TbPlantingPlan plan = new TbPlantingPlan();
    PlantingPlanAnalyzeServiceImpl service;
    CultivationAlgorithmConfig config;
    boolean failSubmission, failExecution, mismatchReport, failParentReport;
    String runtimeInstance = "runtime-a";
    int failedTaskNumber;

    @BeforeEach void setup() {
        plan.setId(77L); plan.setFarmId(1L); plan.setStatus("draft"); plan.setInputParams("{}");
        when(plans.getById(77L)).thenReturn(plan);
        when(mapper.lockById(77L)).thenReturn(77L);
        when(plans.getDetailById(77L)).thenAnswer(i -> {
            var vo = new PlantingPlanVO(); vo.setId(77L); vo.setStatus(plan.getStatus());
            return vo;
        });
        when(area.code()).thenReturn("SHANGHAI");
        when(soil.requireAllReady(plan)).thenReturn(List.of(ready(1L), ready(2L)));
        when(mapper.selectFieldCentroidsByIds(anyLong(),anyString(),anyCollection()))
                .thenReturn(List.of(location(1L),location(2L)));
        when(storage.exists(anyString())).thenReturn(CompletableFuture.completedFuture(true));
        service = new PlantingPlanAnalyzeServiceImpl();
        ReflectionTestUtils.setField(service,"plantingPlanService",plans);
        ReflectionTestUtils.setField(service,"plantingPlanMapper",mapper);
        ReflectionTestUtils.setField(service,"farmScopeService",scope);
        ReflectionTestUtils.setField(service,"spatialServiceAreaService",area);
        ReflectionTestUtils.setField(service,"cultivationSoilEligibilityService",soil);
        ReflectionTestUtils.setField(service,"rustFsObjectService",storage);
        ReflectionTestUtils.setField(service,"objectMapper",json);
        ReflectionTestUtils.setField(service,"storageNamespace","test-bucket");
        config = new CultivationAlgorithmConfig();
        config.setChildMaxConcurrency(1);
        ReflectionTestUtils.setField(service,"cultivationAlgorithmConfig",config);
        var client = WebClient.builder().baseUrl("http://unit.invalid").exchangeFunction(request -> {
            String path=request.url().getPath();
            String body;
            if(path.equals("/health")) { healthChecks.incrementAndGet(); body="{\"data\":{\"ok\":true}}"; }
            else if(path.equals("/analyze")) {
                submissions.incrementAndGet();
                if(failSubmission) return Mono.just(ClientResponse.create(HttpStatus.BAD_REQUEST).build());
                if(transientSubmissionFailures.getAndUpdate(value -> Math.max(0,value-1))>0)
                    return Mono.just(ClientResponse.create(HttpStatus.SERVICE_UNAVAILABLE).build());
                int n=acceptedSubmissions.incrementAndGet();
                body="{\"data\":{\"task_id\":\"task-"+n+"\",\"canonical_execution\":{\"source_commit\":\"accepted\",\"contract_fingerprint\":\"fingerprint\",\"runtime_instance_id\":\""+runtimeInstance+"\"}}}";
            } else if(path.startsWith("/progress/")) {
                if(missingTasks.contains(path.substring(path.lastIndexOf('/')+1)))
                    return Mono.just(ClientResponse.create(HttpStatus.NOT_FOUND).build());
                if(transientProgressFailures.getAndUpdate(value -> Math.max(0,value-1))>0)
                    return Mono.just(ClientResponse.create(HttpStatus.SERVICE_UNAVAILABLE).build());
                String n=path.substring(path.lastIndexOf('-')+1);
                String identity="\"canonical_execution\":{\"source_commit\":\"accepted\",\"contract_fingerprint\":\"fingerprint\",\"runtime_instance_id\":\""+runtimeInstance+"\"}";
                body=runningTasks.contains("task-"+n)
                    ? "{\"data\":{\"status\":\"RUNNING\",\"progress\":30,"+identity+"}}"
                    : (failExecution || Integer.parseInt(n)==failedTaskNumber)
                    ? "{\"data\":{\"status\":\"FAILED\",\"error\":\"required input\","+identity+"}}"
                    : "{\"data\":{\"status\":\"SUCCESS\",\"report_id\":\"report-"+n+"\","+identity+"}}";
            } else if(path.startsWith("/download/json/")) {
                if(transientResultFailures.getAndUpdate(value -> Math.max(0,value-1))>0)
                    return Mono.just(ClientResponse.create(HttpStatus.SERVICE_UNAVAILABLE).build());
                String report=path.substring(path.lastIndexOf('/')+1);
                String n=report.substring(report.lastIndexOf('-')+1);
                body="{\"report_id\":\""+(mismatchReport?"wrong":report)+"\",\"plan\":{\"original_input\":{\"fieldId\":\""+resultFieldIds.getOrDefault("task-"+n,n)+"\"},\"ok\":true}}";
            }
            else if(path.equals("/report/parent/pdf")) {
                parentReports.incrementAndGet();
                if(failParentReport) return Mono.just(ClientResponse.create(HttpStatus.BAD_REQUEST).build());
                if(transientParentReportFailures.getAndUpdate(value -> Math.max(0,value-1))>0)
                    return Mono.just(ClientResponse.create(HttpStatus.SERVICE_UNAVAILABLE).build());
                body="%PDF-parent-report";
            }
            else if(path.startsWith("/download/pdf/")) body="%PDF-unit-test";
            else body="{\"data\":{\"targetYield\":600}}";
            return Mono.just(ClientResponse.create(HttpStatus.OK).header("Content-Type",
                path.startsWith("/download/pdf/")?"application/pdf":"application/json").body(body).build());
        }).build();
        ReflectionTestUtils.setField(service,"cultivationAlgorithmWebClient",client);
    }
    private CultivationSoilEligibilityVO ready(Long id) {
        var sample=new SoilNutrientVO(); sample.setId(id+100); sample.setAssignmentType("IN_FIELD_MEASURED");
        sample.setOrganicMatterGKg(BigDecimal.valueOf(id+10)); sample.setTotalNGKg(BigDecimal.ONE);
        sample.setTotalPGKg(BigDecimal.ONE); sample.setTotalKGKg(BigDecimal.TEN); sample.setPh(BigDecimal.valueOf(7));
        return new PrimarySoilSampleService().executionReadiness(id,sample);
    }
    private SoilFieldCentroidDTO location(Long id) {
        var row=new SoilFieldCentroidDTO();row.setId(id);row.setName("田块 "+id);
        row.setCenterLng(BigDecimal.valueOf(121+id*0.01));row.setCenterLat(BigDecimal.valueOf(31+id*0.01));return row;
    }
    private void useRecoveryTaskMapping() {
        resultFieldIds.put("task-2","1");
        resultFieldIds.put("task-3","2");
    }
    @Test void multiFieldProducesDistinctStructuredResultsAndExactlyOneParentReport() throws Exception {
        service.submitAnalyze(77L);
        assertEquals(1,submissions.get());
        verify(mapper).clearAnalysisOutputs(77L);
        var frozen=json.readTree(plan.getResultJson()).path("fields");
        for(int i=0;i<2;i++) {
            assertTrue(frozen.get(i).path("inputPayload").path("externalSoil").path("moisture_g_per_kg").isNull());
            assertEquals("田块 "+(i+1),frozen.get(i).path("inputPayload").path("decisionField").asText());
            assertEquals(101+i,frozen.get(i).path("soilEligibility").path("variables")
                    .path("total_n_g_per_kg").path("sourceTestId").asLong());
        }
        assertNotEquals(frozen.get(0).path("inputPayload").path("longitude"),frozen.get(1).path("inputPayload").path("longitude"));
        service.syncProgress(77L);assertEquals("running",plan.getStatus());assertEquals(2,submissions.get());
        service.syncProgress(77L);assertEquals("success",plan.getStatus());
        var results=json.readTree(plan.getResultJson()).path("fields");
        assertEquals("report-1",results.get(0).path("reportId").asText());
        assertEquals("report-2",results.get(1).path("reportId").asText());
        assertTrue(results.get(0).path("pdfObjectKey").isMissingNode());
        assertTrue(results.get(1).path("pdfObjectKey").isMissingNode());
        assertEquals("parent-77",plan.getAlgorithmReportId());
        assertEquals("planting-plan/77/result_plan.pdf",plan.getPdfObjectKey());
        assertEquals("test-bucket",plan.getExecutionStorageNamespace());
        assertEquals(1,parentReports.get());
        verify(storage,times(1)).uploadBytes(eq("planting-plan/77/result_plan.pdf"),any(byte[].class),eq("application/pdf"));
        service.getPdfPresignedUrl(77L);
        verify(storage).presignDownload("planting-plan/77/result_plan.pdf",null);
    }
    @Test void boundedConcurrencyKeepsAtMostFourChildrenActiveAndPreservesReportOrder() throws Exception {
        List<CultivationSoilEligibilityVO> samples=new ArrayList<>();
        List<SoilFieldCentroidDTO> locations=new ArrayList<>();
        for(long id=1;id<=10;id++){samples.add(ready(id));locations.add(location(id));}
        when(soil.requireAllReady(plan)).thenReturn(samples);
        when(mapper.selectFieldCentroidsByIds(anyLong(),anyString(),anyCollection())).thenReturn(locations);
        config.setChildMaxConcurrency(4);

        service.submitAnalyze(77L);
        assertEquals(4,submissions.get());
        assertEquals(1,healthChecks.get());
        var first=json.readTree(plan.getResultJson()).path("fields");
        assertEquals(4,countStatus(first,"RUNNING"));

        service.syncProgress(77L);
        assertEquals(8,submissions.get());
        assertEquals(4,countStatus(json.readTree(plan.getResultJson()).path("fields"),"RUNNING"));
        service.syncProgress(77L);
        assertEquals(10,submissions.get());
        assertEquals(2,countStatus(json.readTree(plan.getResultJson()).path("fields"),"RUNNING"));
        service.syncProgress(77L);

        assertEquals("success",plan.getStatus());
        assertEquals(1,parentReports.get());
        var fields=json.readTree(plan.getResultJson()).path("fields");
        for(int i=0;i<10;i++) {
            assertEquals(String.valueOf(i+1),fields.get(i).path("fieldId").asText());
            assertEquals("report-"+(i+1),fields.get(i).path("reportId").asText());
        }
    }
    @Test void configuredConcurrencyIsClampedToEight() {
        List<CultivationSoilEligibilityVO> samples=new ArrayList<>();
        List<SoilFieldCentroidDTO> locations=new ArrayList<>();
        for(long id=1;id<=10;id++){samples.add(ready(id));locations.add(location(id));}
        when(soil.requireAllReady(plan)).thenReturn(samples);
        when(mapper.selectFieldCentroidsByIds(anyLong(),anyString(),anyCollection())).thenReturn(locations);
        config.setChildMaxConcurrency(99);

        service.submitAnalyze(77L);

        assertEquals(8,submissions.get());
        assertEquals(1,healthChecks.get());
    }

    private int countStatus(com.fasterxml.jackson.databind.JsonNode fields,String status) {
        int count=0;
        for(var field:fields) if(status.equals(field.path("status").asText())) count++;
        return count;
    }
    @Test void missingRequiredInputPreventsEverySubmission() {
        when(soil.requireAllReady(plan)).thenThrow(new BusinessException(422,"field 2: total_n_g_per_kg"));
        assertThrows(BusinessException.class,()->service.submitAnalyze(77L));
        assertEquals(0,submissions.get());assertEquals("draft",plan.getStatus());
        verify(mapper,never()).clearAnalysisOutputs(anyLong());
    }
    @Test void missingFieldLocationPreventsEverySubmission() {
        when(mapper.selectFieldCentroidsByIds(anyLong(),anyString(),anyCollection())).thenReturn(List.of(location(1L)));
        assertThrows(BusinessException.class,()->service.submitAnalyze(77L));assertEquals(0,submissions.get());
    }
    @Test void failedDispatchIsPersistedAndNeverLooksUnsubmitted() throws Exception {
        failSubmission=true;service.submitAnalyze(77L);
        assertEquals("failed",plan.getStatus());
        assertEquals("NOT_SUBMITTED",json.readTree(plan.getResultJson()).path("fields").get(1).path("status").asText());
        verify(plans).updateById(plan);
    }
    @Test void failedFieldDoesNotExecuteNextFieldOrClaimBatchSuccess() {
        service.submitAnalyze(77L);failExecution=true;service.syncProgress(77L);
        assertEquals("failed",plan.getStatus());assertEquals(1,submissions.get());
    }
    @Test void concurrentFailureDrainsStartedChildrenAndNeverDispatchesPendingFields() throws Exception {
        List<CultivationSoilEligibilityVO> samples=new ArrayList<>();
        List<SoilFieldCentroidDTO> locations=new ArrayList<>();
        for(long id=1;id<=10;id++){samples.add(ready(id));locations.add(location(id));}
        when(soil.requireAllReady(plan)).thenReturn(samples);
        when(mapper.selectFieldCentroidsByIds(anyLong(),anyString(),anyCollection())).thenReturn(locations);
        config.setChildMaxConcurrency(4);
        failedTaskNumber=2;

        service.submitAnalyze(77L);
        assertEquals(4,submissions.get());
        service.syncProgress(77L);

        assertEquals("failed",plan.getStatus());
        assertEquals(4,submissions.get());
        assertEquals(0,parentReports.get());
        var fields=json.readTree(plan.getResultJson()).path("fields");
        assertEquals("SUCCESS",fields.get(0).path("status").asText());
        assertEquals("FAILED",fields.get(1).path("status").asText());
        assertEquals("SUCCESS",fields.get(2).path("status").asText());
        assertEquals("SUCCESS",fields.get(3).path("status").asText());
        for(int i=4;i<10;i++) assertEquals("NOT_SUBMITTED",fields.get(i).path("status").asText());
        verifyNoInteractions(storage);
    }
    @Test void wrongReportIdentityFailsParentAndStopsTheQueue() {
        service.submitAnalyze(77L);mismatchReport=true;
        service.syncProgress(77L);assertEquals("failed",plan.getStatus());
        assertEquals("NOT_SUBMITTED",assertDoesNotThrow(()->json.readTree(plan.getResultJson()))
                .path("fields").get(1).path("status").asText());
        verifyNoInteractions(storage);
    }
    @Test void parentReportFailureCannotClaimParentSuccess() {
        service.submitAnalyze(77L);service.syncProgress(77L);failParentReport=true;service.syncProgress(77L);
        assertEquals("failed",plan.getStatus());assertNull(plan.getPdfObjectKey());
        assertEquals("FAILED",assertDoesNotThrow(()->json.readTree(plan.getResultJson()))
                .path("reportStatus").asText());
        verifyNoInteractions(storage);
    }
    @Test void transientProgressFailureStaysRunningAndSchedulerRecovers() throws Exception {
        transientProgressFailures.set(1);
        service.submitAnalyze(77L);

        service.syncProgressInternal(77L);
        assertEquals("running",plan.getStatus());
        var afterFailure=json.readTree(plan.getResultJson()).path("fields");
        assertEquals("RUNNING",afterFailure.get(0).path("status").asText());
        assertEquals(1,afterFailure.get(0).path("metrics").path("transientFailureCount").asInt());

        service.syncProgressInternal(77L);
        service.syncProgressInternal(77L);
        assertEquals("success",plan.getStatus());
        assertEquals(1,parentReports.get());
    }
    @Test void transientResultDownloadStaysRunningAndRetriesWithoutDuplicateSubmission() {
        transientResultFailures.set(1);
        service.submitAnalyze(77L);
        service.syncProgressInternal(77L);

        assertEquals("running",plan.getStatus());
        assertEquals(1,submissions.get());
        service.syncProgressInternal(77L);
        service.syncProgressInternal(77L);
        assertEquals("success",plan.getStatus());
        assertEquals(2,submissions.get());
    }
    @Test void transientParentReportFailureRetriesAtParentLevel() throws Exception {
        transientParentReportFailures.set(1);
        service.submitAnalyze(77L);
        service.syncProgressInternal(77L);
        service.syncProgressInternal(77L);

        assertEquals("running",plan.getStatus());
        assertEquals("RETRY_WAIT",json.readTree(plan.getResultJson()).path("reportStatus").asText());
        assertNull(plan.getPdfObjectKey());
        service.syncProgressInternal(77L);
        assertEquals("success",plan.getStatus());
        assertEquals(2,parentReports.get());
    }
    @Test void uploadedParentMustBeHeadVisibleBeforePlanCanSucceed() throws Exception {
        when(storage.exists("planting-plan/77/result_plan.pdf"))
                .thenReturn(CompletableFuture.completedFuture(false));
        service.submitAnalyze(77L);
        service.syncProgressInternal(77L);
        service.syncProgressInternal(77L);

        assertEquals("running",plan.getStatus());
        assertNull(plan.getPdfObjectKey());
        assertEquals("RETRY_WAIT",json.readTree(plan.getResultJson()).path("reportStatus").asText());
        verify(storage).uploadBytes(eq("planting-plan/77/result_plan.pdf"),any(byte[].class),eq("application/pdf"));
        verify(storage).exists("planting-plan/77/result_plan.pdf");
    }
    @Test void missingHistoricalObjectReturnsGoneInsteadOfDeadPresignedUrl() {
        plan.setStatus("success");
        plan.setPdfObjectKey("planting-plan/77/result_plan.pdf");
        when(storage.exists(plan.getPdfObjectKey())).thenReturn(CompletableFuture.completedFuture(false));

        BusinessException error=assertThrows(BusinessException.class,()->service.getPdfPresignedUrl(77L));

        assertEquals(410,error.getCode());
        assertTrue(error.getMessage().contains("历史 PDF 产物缺失"));
        verify(storage,never()).presignDownload(anyString(),any());
    }
    @Test void foreignStorageNamespaceCannotAdvanceOrIssueADeadUrl() {
        plan.setStatus("running");
        plan.setPdfObjectKey("planting-plan/77/result_plan.pdf");
        plan.setExecutionStorageNamespace("other-bucket");

        BusinessException progressError=assertThrows(BusinessException.class,()->service.syncProgressInternal(77L));
        BusinessException urlError=assertThrows(BusinessException.class,()->service.getPdfPresignedUrl(77L));

        assertEquals(409,progressError.getCode());
        assertEquals(409,urlError.getCode());
        verifyNoInteractions(storage);
    }
    @Test void transientChildSubmissionRetriesWithoutMarkingTheFieldFailed() throws Exception {
        transientSubmissionFailures.set(1);
        service.submitAnalyze(77L);
        assertEquals("running",plan.getStatus());
        assertEquals("PENDING",json.readTree(plan.getResultJson()).path("fields").get(0).path("status").asText());

        service.syncProgressInternal(77L);
        assertEquals("RUNNING",json.readTree(plan.getResultJson()).path("fields").get(0).path("status").asText());
        service.syncProgressInternal(77L);
        service.syncProgressInternal(77L);
        assertEquals("success",plan.getStatus());
    }
    @Test void canonicalRestartAfterAcceptResubmitsBoundedlyWithOneEffectiveResult() throws Exception {
        useRecoveryTaskMapping();
        runningTasks.add("task-1");
        service.submitAnalyze(77L);
        runtimeInstance="runtime-b";

        service.syncProgressInternal(77L);
        var recovered=json.readTree(plan.getResultJson()).path("fields").get(0);
        assertEquals("RUNNING",recovered.path("status").asText());
        assertEquals("task-2",recovered.path("taskId").asText());
        assertEquals(2,recovered.path("attempt").asInt());
        assertEquals("SUPERSEDED",recovered.path("attempts").get(0).path("status").asText());
        assertEquals("ACCEPTED",recovered.path("attempts").get(1).path("status").asText());
        assertEquals(recovered.path("inputFingerprint").asText(),
                recovered.path("attempts").get(1).path("inputFingerprint").asText());

        service.syncProgressInternal(77L);
        service.syncProgressInternal(77L);
        assertEquals("success",plan.getStatus());
        assertEquals(3,submissions.get());
        assertEquals(1,parentReports.get());
        var finished=json.readTree(plan.getResultJson()).path("fields").get(0);
        assertEquals("SUCCESS",finished.path("attempts").get(1).path("status").asText());
        assertEquals(1,countAttemptStatus(finished.path("attempts"),"SUCCESS"));
    }
    @Test void canonicalRestartDuringRunningIsDetectedWithoutWaitingForTotalDeadline() throws Exception {
        useRecoveryTaskMapping();
        runningTasks.add("task-1");
        service.submitAnalyze(77L);
        service.syncProgressInternal(77L);
        assertEquals(1,submissions.get());

        runtimeInstance="runtime-b";
        service.syncProgressInternal(77L);
        assertEquals(2,submissions.get());
        assertEquals("task-2",json.readTree(plan.getResultJson()).path("fields").get(0).path("taskId").asText());
        service.syncProgressInternal(77L);
        service.syncProgressInternal(77L);

        assertEquals("success",plan.getStatus());
        assertEquals(1,parentReports.get());
    }
    @Test void canonicalRestartAfterChildResultUsesPersistedResultWithoutResubmit() throws Exception {
        service.submitAnalyze(77L);
        runtimeInstance="runtime-b";

        service.syncProgressInternal(77L);
        service.syncProgressInternal(77L);

        assertEquals("success",plan.getStatus());
        assertEquals(2,submissions.get());
        assertEquals(1,parentReports.get());
        var field=json.readTree(plan.getResultJson()).path("fields").get(0);
        assertTrue(field.path("resultObservedAfterRuntimeRestart").asBoolean());
        assertEquals(1,field.path("attempts").size());
        assertEquals("SUCCESS",field.path("attempts").get(0).path("status").asText());
    }
    @Test void definitiveMissingAcceptedTaskResubmitsOnceAndCompletes() throws Exception {
        useRecoveryTaskMapping();
        missingTasks.add("task-1");
        service.submitAnalyze(77L);

        service.syncProgressInternal(77L);
        service.syncProgressInternal(77L);
        service.syncProgressInternal(77L);

        assertEquals("success",plan.getStatus());
        assertEquals(3,submissions.get());
        assertEquals(1,parentReports.get());
    }
    @Test void permanentProgress404FailsClosed() {
        missingTasks.add("task-1");
        missingTasks.add("task-2");
        service.submitAnalyze(77L);
        service.syncProgressInternal(77L);
        service.syncProgressInternal(77L);
        assertEquals("failed",plan.getStatus());
    }

    private int countAttemptStatus(com.fasterxml.jackson.databind.JsonNode attempts,String status) {
        int count=0;
        for(var attempt:attempts) if(status.equals(attempt.path("status").asText())) count++;
        return count;
    }
    @Test void persistedRunningPlanWithoutTaskIdentityFailsClosed() {
        plan.setStatus("running");
        plan.setResultJson(null);
        plan.setAlgorithmTaskId(null);
        plan.setAnalyzeStartTime(new Date());
        service.syncProgressInternal(77L);
        assertEquals("failed",plan.getStatus());
        assertTrue(plan.getErrorMessage().contains("identity"));
    }
    @Test void persistedRunningFieldWithoutSubmissionTimestampFailsClosed() throws Exception {
        service.submitAnalyze(77L);
        var root=json.readValue(plan.getResultJson(),Map.class);
        ((Map<?,?>)((List<?>)root.get("fields")).get(0)).remove("submittedAt");
        plan.setResultJson(json.writeValueAsString(root));
        service.syncProgressInternal(77L);
        assertEquals("failed",plan.getStatus());
    }
    @Test void defaultTaskDeadlineSupports115FieldsAndRemainsBounded() throws Exception {
        assertEquals(900000,new CultivationAlgorithmConfig().getPollMaxWaitMs());
        String yaml=java.nio.file.Files.readString(java.nio.file.Path.of("src/main/resources/application.yml"));
        assertTrue(yaml.contains("CULTIVATION_TASK_TIMEOUT_MS:900000"));
    }
    @Test void internalSchedulerCompletionDoesNotRequireRequestAuthentication() {
        when(soil.requireAllReady(plan)).thenReturn(List.of(ready(1L)));
        when(mapper.selectFieldCentroidsByIds(anyLong(),anyString(),anyCollection()))
                .thenReturn(List.of(location(1L)));
        service.submitAnalyze(77L);clearInvocations(scope,soil);
        service.syncProgressInternal(77L);
        verifyNoInteractions(scope,soil);
        assertEquals("success",plan.getStatus());
    }
    @Test void progressResponseIsLightweightAndReportsCounts() {
        service.submitAnalyze(77L);
        PlantingPlanVO progress=service.syncProgress(77L);
        assertNull(progress.getResultJson());assertNull(progress.getResultSummary());assertNull(progress.getFields());
        assertEquals(2,progress.getTotalFields());assertEquals(1,progress.getCompletedFields());
        assertEquals(1,progress.getRunningFields());assertEquals(2,progress.getPerFieldStatus().size());
    }
    @Test void mocked115FieldsKeepOrderAndCreateOneReport() throws Exception {
        List<CultivationSoilEligibilityVO> samples=new ArrayList<>();
        List<SoilFieldCentroidDTO> locations=new ArrayList<>();
        for(long id=1;id<=115;id++){samples.add(ready(id));locations.add(location(id));}
        when(soil.requireAllReady(plan)).thenReturn(samples);
        when(mapper.selectFieldCentroidsByIds(anyLong(),anyString(),anyCollection())).thenReturn(locations);
        service.submitAnalyze(77L);
        for(int i=0;i<115;i++) service.syncProgress(77L);
        assertEquals("success",plan.getStatus());assertEquals(115,submissions.get());assertEquals(1,parentReports.get());
        var fields=json.readTree(plan.getResultJson()).path("fields");assertEquals(115,fields.size());
        for(int i=0;i<115;i++) assertEquals(String.valueOf(i+1),fields.get(i).path("fieldId").asText());
        verify(storage,times(1)).uploadBytes(eq("planting-plan/77/result_plan.pdf"),any(byte[].class),eq("application/pdf"));
    }
    @Test void runningPlanCannotSubmitAgain() {
        service.submitAnalyze(77L);assertThrows(BusinessException.class,()->service.submitAnalyze(77L));
        assertEquals(1,submissions.get());
    }
    @Test void rowLockFlushesThePreAuthorizationReadCache() throws Exception {
        var options=PlantingPlanMapper.class.getMethod("lockById",Long.class)
                .getAnnotation(org.apache.ibatis.annotations.Options.class);
        assertFalse(options.useCache());
        assertEquals(org.apache.ibatis.annotations.Options.FlushCachePolicy.TRUE,options.flushCache());
    }
}
