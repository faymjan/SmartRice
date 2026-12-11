package com.smartrice.gis.busi;

import com.smartrice.gis.service.impl.CogRegistrationLedger;
import com.smartrice.gis.service.impl.CogRegistrationService;
import org.junit.jupiter.api.Test;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

import static org.junit.jupiter.api.Assertions.*;

class CogDurableClaimContractTest {
    @Test void reservationAndAcceptConfirmationCommitInSeparateNewTransactions() throws Exception {
        var reserve = CogRegistrationLedger.class.getMethod("reserve", Long.class);
        var confirm = CogRegistrationLedger.class.getMethod("confirm",
                CogRegistrationLedger.Reservation.class, String.class);
        assertEquals(Propagation.REQUIRES_NEW, reserve.getAnnotation(Transactional.class).propagation());
        assertEquals(Propagation.REQUIRES_NEW, confirm.getAnnotation(Transactional.class).propagation());
        assertNull(CogRegistrationService.class.getMethod("ensure", Long.class)
                .getAnnotation(Transactional.class), "external Python call must occur after reservation commit");
    }
}
