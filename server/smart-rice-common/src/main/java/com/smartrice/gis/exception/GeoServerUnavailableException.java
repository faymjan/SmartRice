package com.smartrice.gis.exception;

/** Transport failure whose first root cause is logged by the upstream proxy. */
public class GeoServerUnavailableException extends BusinessException {
    public GeoServerUnavailableException(Throwable cause) {
        super(503, "本地 GeoServer 暂不可用", cause);
    }
}
