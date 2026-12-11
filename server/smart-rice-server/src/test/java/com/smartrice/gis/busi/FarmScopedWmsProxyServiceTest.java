package com.smartrice.gis.busi;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.smartrice.gis.exception.BusinessException;
import com.smartrice.gis.mapper.WmsServiceMapper;
import com.smartrice.gis.mapper.busi.BusiPrescriptionTaskMapper;
import com.smartrice.gis.models.domain.busi.BusiPrescriptionTask;
import com.smartrice.gis.service.FarmScopeService;
import com.smartrice.gis.service.FarmScopedWmsProxyService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class FarmScopedWmsProxyServiceTest {
    private BusiPrescriptionTaskMapper taskMapper;
    private WmsServiceMapper wmsServiceMapper;
    private FarmScopeService farmScopeService;
    private FarmScopedWmsProxyService service;

    @BeforeEach
    void setUp() throws Exception {
        taskMapper = mock(BusiPrescriptionTaskMapper.class);
        wmsServiceMapper = mock(WmsServiceMapper.class);
        farmScopeService = mock(FarmScopeService.class);
        service = new FarmScopedWmsProxyService();
        inject(service, "taskMapper", taskMapper);
        inject(service, "wmsServiceMapper", wmsServiceMapper);
        inject(service, "farmScopeService", farmScopeService);
        inject(service, "objectMapper", new ObjectMapper());
    }

    @Test
    void nonFarmShanghaiTaskReachesNormalWmsValidationAfterOwnerAuthorization() {
        BusiPrescriptionTask task = validNonFarmTask(101L);
        when(taskMapper.selectById(101L)).thenReturn(task);

        BusinessException error = assertThrows(BusinessException.class,
                () -> service.proxy(101L, Map.of("REQUEST", "NOT_ALLOWED")));

        assertEquals(400, error.getCode());
        verify(farmScopeService).requireTaskAccess(101L, null);
    }

    @Test
    void nonFarmTaskStillFailsClosedForCrossUserAccess() {
        BusiPrescriptionTask task = validNonFarmTask(102L);
        when(taskMapper.selectById(102L)).thenReturn(task);
        doThrow(new BusinessException(404, "处方任务不存在"))
                .when(farmScopeService).requireTaskAccess(102L, null);

        assertEquals(404, assertThrows(BusinessException.class,
                () -> service.proxy(102L, Map.of("REQUEST", "GETMAP"))).getCode());
    }

    @Test
    void emptyFarmRegistryExposesNoAvailableLayers() {
        when(farmScopeService.requireActiveFarm(null)).thenReturn(101L);
        when(wmsServiceMapper.selectList(any())).thenReturn(List.of());

        assertTrue(service.listAvailableFarmLayerNames().isEmpty());
    }

    @Test
    @SuppressWarnings("unchecked")
    void outageLogsFirstCauseOnceAndStartsANewDiagnosticAfterRecovery() throws Exception {
        var client = mock(java.net.http.HttpClient.class);
        var response = (java.net.http.HttpResponse<byte[]>) mock(java.net.http.HttpResponse.class);
        when(response.statusCode()).thenReturn(200);
        when(response.headers()).thenReturn(java.net.http.HttpHeaders.of(Map.of("Content-Type", List.of("image/png")), (a,b)->true));
        when(response.body()).thenReturn(new byte[]{1,2,3});
        when(client.send(any(), org.mockito.ArgumentMatchers.<java.net.http.HttpResponse.BodyHandler<byte[]>>any()))
                .thenThrow(new java.net.ConnectException("Connection refused"))
                .thenThrow(new java.net.ConnectException("Connection refused"))
                .thenReturn(response)
                .thenThrow(new java.net.ConnectException("Connection refused again"));
        inject(service,"httpClient",client);
        inject(service,"geoserverBaseUrl","http://127.0.0.1:8080/geoserver");
        var logger = (ch.qos.logback.classic.Logger) org.slf4j.LoggerFactory.getLogger(FarmScopedWmsProxyService.class);
        var appender = new ch.qos.logback.core.read.ListAppender<ch.qos.logback.classic.spi.ILoggingEvent>();
        appender.start();
        logger.addAppender(appender);
        try {
            var params = Map.of("REQUEST","GetLegendGraphic","LAYER","paddy:test","STYLE","test_style");
            var allowed = java.util.Set.of("paddy:test");
            var first = assertThrows(com.smartrice.gis.exception.GeoServerUnavailableException.class,
                    () -> service.proxyRegisteredProductLayer(params,allowed));
            assertTrue(first.getCause() instanceof java.net.ConnectException);
            assertEquals(503,new com.smartrice.gis.exception.GlobalExceptionHandler().handleGeoServerUnavailable(first).getStatusCode().value());
            assertThrows(com.smartrice.gis.exception.GeoServerUnavailableException.class,
                    () -> service.proxyRegisteredProductLayer(params,allowed));
            assertEquals(0,appender.list.stream().filter(e->e.getThrowableProxy()!=null).count());
            assertEquals(200,service.proxyRegisteredProductLayer(params,allowed).status());
            assertThrows(com.smartrice.gis.exception.GeoServerUnavailableException.class,
                    () -> service.proxyRegisteredProductLayer(params,allowed));
            assertEquals(0,appender.list.stream().filter(e->e.getThrowableProxy()!=null).count());
            assertEquals(2, appender.list.stream()
                    .filter(e -> e.getFormattedMessage().contains("phase=FIRST_FAILURE"))
                    .count());
            var request = org.mockito.ArgumentCaptor.forClass(java.net.http.HttpRequest.class);
            verify(client,org.mockito.Mockito.times(4)).send(request.capture(), org.mockito.ArgumentMatchers.<java.net.http.HttpResponse.BodyHandler<byte[]>>any());
            assertTrue(request.getValue().uri().getQuery().contains("STYLE=test_style"));
        } finally {
            logger.detachAppender(appender);
            appender.stop();
        }
    }

    @Test
    void paddyProductProxyRejectsUnknownLayerBeforeCallingUpstream() {
        BusinessException error = assertThrows(BusinessException.class, () -> service.proxyRegisteredProductLayer(
                Map.of("REQUEST", "GetMap", "LAYERS", "paddy_condition:unknown"),
                java.util.Set.of("paddy_condition:SH_GY_TIFF")));
        assertEquals(404, error.getCode());
    }

    private BusiPrescriptionTask validNonFarmTask(Long id) {
        BusiPrescriptionTask task = new BusiPrescriptionTask();
        task.setId(id);
        task.setFarmId(null);
        task.setScopeStatus("VALID");
        return task;
    }

    private static void inject(Object target, String name, Object value) throws Exception {
        Field field = target.getClass().getDeclaredField(name);
        field.setAccessible(true);
        field.set(target, value);
    }
}
