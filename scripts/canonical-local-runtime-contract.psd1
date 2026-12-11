@{
    RuntimeBaseRoot = 'E:\A-PL\rice-algorithms-runtime'
    StartupTimeoutSeconds = 60
    PythonCandidates = @(
        'G:\PL\Python\anaconda3\python.exe'
        'E:\A-PL\rice-algorithms\.venv\Scripts\python.exe'
    )

    Services = @(
        @{
            Name = 'cultivation'
            Label = 'CULTIVATION'
            Port = 18001
            PinKey = 'cultivation'
            ModuleDirectory = 'cultivation_algorithm'
            App = 'main:app'
            ProcessMarker = 'main'
            EntryPoint = 'cultivation_algorithm/main.py'
            ServiceId = 'cultivation_algorithm'
            AlgorithmKey = 'cultivation'
            ContractVersion = 'cultivation-service/1.0'
            MachineRateUnit = 'NOT_APPLICABLE'
            RateSemantics = $null
            RequiredEndpoints = @(
                'GET /api/health'
                'GET /api/version'
                'GET /api/manifest'
                'POST /api/full-plan/pdf/save'
                'GET /api/progress/{task_id}'
                'GET /api/download/json/{report_id}'
                'GET /api/download/pdf/{report_id}'
            )
        }
        @{
            Name = 'm3m'
            Label = 'M3M'
            Port = 18255
            PinKey = 'm3m'
            ModuleDirectory = 'uav_multispectral_fertilizer'
            App = 'web_app:app'
            ProcessMarker = 'web_app'
            EntryPoint = 'uav_multispectral_fertilizer/web_app.py'
            ServiceId = 'uav_multispectral_fertilizer'
            AlgorithmKey = 'multispectral_fertilization'
            ContractVersion = 'fertilizer-dose-control/1.0'
            MachineRateUnit = 'kg/mu'
            RateSemantics = 'fertilizer_product'
            RequiredEndpoints = @(
                'GET /api/health'
                'GET /api/version'
                'GET /api/manifest'
                'POST /api/start-prescription'
                'GET /api/progress/{task_id}'
                'GET /api/report/{task_id}'
            )
        }
        @{
            Name = 'rgb'
            Label = 'RGB'
            Port = 18256
            PinKey = 'rgb'
            ModuleDirectory = 'rgb_fertilizer'
            App = 'web_app:app'
            ProcessMarker = 'web_app'
            EntryPoint = 'rgb_fertilizer/web_app.py'
            ServiceId = 'rgb_fertilizer'
            AlgorithmKey = 'rgb_fertilization'
            ContractVersion = 'fertilizer-dose-control/1.0'
            MachineRateUnit = 'kg/mu'
            RateSemantics = 'fertilizer_product'
            RequiredEndpoints = @(
                'GET /api/health'
                'GET /api/version'
                'GET /api/manifest'
                'POST /api/start-prescription'
                'GET /api/progress/{task_id}'
                'GET /api/download-zip/{task_basename}'
            )
        }
        @{
            Name = 'satellite'
            Label = 'SATELLITE'
            Port = 24255
            PinKey = 'satellite'
            ModuleDirectory = 'satellite_fertilizer'
            App = 'web_app:app'
            ProcessMarker = 'web_app'
            EntryPoint = 'satellite_fertilizer/web_app.py'
            ServiceId = 'satellite_fertilizer'
            AlgorithmKey = 'satellite_fertilization'
            ContractVersion = 'fertilizer-dose-control/1.0'
            MachineRateUnit = 'kg/mu'
            RateSemantics = 'fertilizer_product'
            RequiredEndpoints = @(
                'GET /api/health'
                'GET /api/version'
                'GET /api/manifest'
                'POST /api/generate-prescription-local'
                'POST /api/gen-rx-from-auto'
            )
        }
    )
}
