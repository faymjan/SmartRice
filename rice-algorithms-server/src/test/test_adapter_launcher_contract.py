from pathlib import Path


ADAPTER_ROOT = Path(__file__).resolve().parents[2]
RUN_SCRIPT = ADAPTER_ROOT / "scripts" / "run.ps1"
READINESS_SCRIPT = ADAPTER_ROOT / "scripts" / "check_db_readiness.py"


def _run_script() -> str:
    return RUN_SCRIPT.read_text(encoding="utf-8")


def test_launcher_loads_current_durable_db_secret_on_every_start():
    script = _run_script()
    assert 'scripts\\local-secret-store.ps1' in script
    assert '$AdapterDbPasswordVariable = "RICE_ALGORITHMS_DB_PASSWORD"' in script
    assert '-FileName "SMART_RICE_DB_PASSWORD.dpapi.clixml"' in script
    assert "Import-SmartRiceLocalSecret" in script
    assert script.index("Import-SmartRiceLocalSecret") < script.index("-m uvicorn")


def test_launcher_loads_durable_geoserver_secret_before_starting():
    script = _run_script()
    assert '$GeoServerPasswordVariable = "GEOSERVER_PASSWORD"' in script
    assert '-FileName "GEOSERVER_LOCAL_PASSWORD.dpapi.clixml"' in script
    assert 'SetEnvironmentVariable($GeoServerPasswordVariable, $null' in script
    assert script.index('GEOSERVER_LOCAL_PASSWORD.dpapi.clixml') < script.index("-m uvicorn")


def test_launcher_fails_closed_when_db_secret_or_readiness_is_missing():
    script = _run_script()
    assert "-Required $true" in script
    assert 'throw "Adapter PostgreSQL readiness failed."' in script
    assert script.index("check_db_readiness.py") < script.index("-m uvicorn")


def test_launcher_loads_and_clears_shared_object_storage_credentials():
    script = _run_script()
    assert '@("RGB_S3_ACCESS_KEY", "RGB_S3_SECRET_KEY")' in script
    assert '-FileName "$ObjectStorageVariable.dpapi.clixml"' in script
    assert '-Alias $ObjectStorageVariable' in script
    assert script.index('$ObjectStorageVariable.dpapi.clixml') < script.index('-m uvicorn')
    assert 'SetEnvironmentVariable($ObjectStorageVariable, $null, "Process")' in script


def test_launcher_clears_secret_and_readiness_uses_select_one():
    script = _run_script()
    readiness = READINESS_SCRIPT.read_text(encoding="utf-8")
    assert "SetEnvironmentVariable($AdapterDbPasswordVariable, $null" in script
    assert 'db.query_one("SELECT 1")' in readiness
    assert "ADAPTER_DB_CONNECTION_READY=PASS" in readiness
    assert "ADAPTER_DB_CONNECTION_READY=FAIL" in readiness
    assert "except Exception:" in readiness
    assert "except Exception as" not in readiness
