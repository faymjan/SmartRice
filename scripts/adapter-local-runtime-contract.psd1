@{
    DefaultPort = 18088
    StartupTimeoutSeconds = 60
    VenvRelativePath = '.runtime\venvs\adapter-local'

    HealthProbe = @{
        RequestTimeoutSeconds = 10
        MaxAttempts = 3
        RetryBackoffSeconds = @(1, 2)
    }

    Secrets = @(
        @{ Variable = 'RICE_ALGORITHMS_DB_PASSWORD'; File = 'RICE_ALGORITHMS_DB_PASSWORD.dpapi.clixml' }
        @{ Variable = 'RGB_S3_ACCESS_KEY'; File = 'RGB_S3_ACCESS_KEY.dpapi.clixml' }
        @{ Variable = 'RGB_S3_SECRET_KEY'; File = 'RGB_S3_SECRET_KEY.dpapi.clixml' }
        @{ Variable = 'GEOSERVER_PASSWORD'; File = 'GEOSERVER_LOCAL_PASSWORD.dpapi.clixml' }
    )

    Environment = @{
        RICE_ALGORITHMS_DB_USER = 'smart_rice_app'
        SMART_RICE_ALGORITHM_RUNTIME = 'canonical'
        CANONICAL_CULTIVATION_URL = 'http://127.0.0.1:18001'
        CANONICAL_RGB_URL = 'http://127.0.0.1:18256'
        CANONICAL_UAV_URL = 'http://127.0.0.1:18255'
        CANONICAL_SATELLITE_URL = 'http://127.0.0.1:24255'
        GEOSERVER_BASE_URL = 'http://127.0.0.1:8080/geoserver'
        GEOSERVER_USER = 'admin'
        GEOSERVER_WORKSPACE = 'rice_algorithm_server'
        GEOSERVER_WMS_VERSION = '1.3.0'
        UAV_PERSIST_REQUIRED = '1'
    }

}
