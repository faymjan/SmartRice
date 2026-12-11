package com.smartrice.gis.common.security;

import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;

class RequestTraceFilterTest {

    @Test
    void acceptsOnlyBoundedSafeRequestIdAndClearsMdc() throws Exception {
        RequestTraceFilter filter = new RequestTraceFilter();
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.addHeader(RequestTraceFilter.REQUEST_ID_HEADER, "trace-123");
        MockHttpServletResponse response = new MockHttpServletResponse();

        filter.doFilter(request, response, new MockFilterChain());

        assertEquals("trace-123", response.getHeader(RequestTraceFilter.REQUEST_ID_HEADER));
        assertNull(MDC.get(RequestTraceFilter.REQUEST_ID_MDC_KEY));
    }

    @Test
    void secretBearingOrMalformedRequestIdIsReplaced() {
        String supplied = "TEST_BEARER_TOKEN_7c22\r\nInjected: yes";
        String resolved = RequestTraceFilter.resolveRequestId(supplied);
        assertFalse(resolved.contains("TEST_BEARER_TOKEN_7c22"));
        assertFalse(resolved.contains("\r"));
        assertFalse(resolved.contains("\n"));
    }
}
