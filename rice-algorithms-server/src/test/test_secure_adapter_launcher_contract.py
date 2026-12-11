import json
import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
LAUNCHER = PROJECT_ROOT / "scripts" / "start-adapter-local-secure.ps1"
BOOTSTRAP = PROJECT_ROOT / "scripts" / "ensure-adapter-local-venv.ps1"
CONTRACT = PROJECT_ROOT / "scripts" / "adapter-local-runtime-contract.psd1"
HEALTH_PROBE = PROJECT_ROOT / "scripts" / "adapter-health-probe.ps1"
PIN_LOADER = PROJECT_ROOT / "scripts" / "canonical-runtime-pins.ps1"
PIN_SOURCE = PROJECT_ROOT / "rice-algorithms-server" / "config" / "canonical-runtime-pins.json"
ENSURE_ADAPTER = PROJECT_ROOT / "scripts" / "ensure-adapter-local.ps1"
UNIFIED_LAUNCHER = PROJECT_ROOT / "SMART_RICE_START_LOCAL_SECURE.ps1"
CMD_LAUNCHER = PROJECT_ROOT / "start-adapter.cmd"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_secure_launcher_is_in_unified_start_chain():
    unified = _read(UNIFIED_LAUNCHER)
    cmd = _read(CMD_LAUNCHER)
    assert "[ValidateSet('Backend', 'Frontend', 'Adapter')]" in unified
    assert "scripts\\start-adapter-local-secure.ps1" in unified
    assert "scripts\\ensure-adapter-local.ps1" in cmd
    assert "-AttachLog" in cmd
    assert "start-adapter-local-secure.ps1" in _read(ENSURE_ADAPTER)


def test_runtime_contract_has_one_current_canonical_identity_source():
    contract = _read(CONTRACT)
    launcher = _read(LAUNCHER)
    loader = _read(PIN_LOADER)
    pins = json.loads(_read(PIN_SOURCE))
    assert pins["services"]["rgb"]["integrationStatus"] == "ACTIVE"
    assert re.fullmatch(r"[0-9a-f]{40}", pins["services"]["rgb"]["sourceCommit"])
    assert re.fullmatch(r"[0-9a-f]{64}", pins["services"]["rgb"]["manifestFingerprint"])
    assert not re.search(r"[0-9a-f]{40}", contract)
    assert not re.search(r"[0-9a-f]{64}", contract)
    assert "canonical-runtime-pins.json" in loader
    assert "CanonicalRgb.SourceCommit" in launcher
    assert "CanonicalRgb.ManifestFingerprint" in launcher


def test_launcher_uses_stable_validated_venv_and_never_bootstraps_implicitly():
    contract = _read(CONTRACT)
    launcher = _read(LAUNCHER)
    bootstrap = _read(BOOTSTRAP)
    assert ".runtime\\venvs\\adapter-local" in contract
    assert "adapter-rebuild-20260913" not in launcher + bootstrap + contract
    assert "& $VenvHelper -ProjectRoot $ProjectRoot -VenvPath $VenvPath" in launcher
    assert "-Bootstrap" not in launcher
    assert "-X', 'utf8', '-m', 'pip', 'install'" in bootstrap
    assert "'-X', 'utf8', '-m', 'pip', 'check'" in bootstrap
    assert "'-X', 'utf8', '-m', 'uvicorn', '--version'" in bootstrap


def test_launcher_fails_closed_on_port_without_stopping_owner():
    launcher = _read(LAUNCHER)
    assert launcher.index("Assert-PortAvailable -LocalPort $Port") < launcher.index(
        "Import-SmartRiceLocalSecret"
    )
    occupied_block = launcher[
        launcher.index("function Assert-PortAvailable") : launcher.index(
            "function Clear-AdapterEnvironment"
        )
    ]
    assert "Stop-Process" not in occupied_block
    assert "no process was stopped" in occupied_block
    assert "$listenerPid" in launcher
    assert "$pid" not in launcher.lower()


def test_required_secrets_are_imported_from_durable_store_and_cleared():
    contract = _read(CONTRACT)
    launcher = _read(LAUNCHER)
    expected = {
        "RICE_ALGORITHMS_DB_PASSWORD.dpapi.clixml",
        "RGB_S3_ACCESS_KEY.dpapi.clixml",
        "RGB_S3_SECRET_KEY.dpapi.clixml",
        "GEOSERVER_LOCAL_PASSWORD.dpapi.clixml",
    }
    assert all(name in contract for name in expected)
    assert "Get-SmartRiceLocalSecretStore" not in launcher
    assert "Import-SmartRiceLocalSecret" in launcher
    assert "-Required $true" in launcher
    assert "Clear-AdapterEnvironment -Names $environmentNames" in launcher
    assert launcher.index("Start-Process") < launcher.index(
        "Clear-AdapterEnvironment -Names $environmentNames"
    )


def test_health_identity_and_persistence_gates_are_fail_closed():
    launcher = _read(LAUNCHER)
    health_probe = _read(HEALTH_PROBE)
    combined = launcher + health_probe
    for route in (
        "system/identity", "system/ready", "cultivation/health", "rgb/health",
        "api/version", "api/manifest",
    ):
        assert route in combined
    for property_name in (
        "'canonical_execution'",
        "'source_commit'",
        "'contract_fingerprint'",
        "'persistence'",
        "'progress'",
        "'ok'",
        "'backend'",
        "'source_worktree_dirty'",
    ):
        assert f"-Name {property_name}" in health_probe
    assert "ExpectedSourceCommit" in combined
    assert "Get-AdapterPropertyValue" in health_probe
    assert "Stop-StartedAdapter" in launcher


def test_reuse_health_probe_has_bounded_transient_retry_and_explicit_classes():
    contract = _read(CONTRACT)
    helper = _read(HEALTH_PROBE)
    ensure = _read(ENSURE_ADAPTER)
    assert "RequestTimeoutSeconds = 10" in contract
    assert "MaxAttempts = 3" in contract
    assert "RetryBackoffSeconds = @(1, 2)" in contract
    for error_class in (
        "ADAPTER_HEALTH_PROBE_TIMEOUT",
        "ADAPTER_HEALTH_CONNECTION_ERROR",
        "ADAPTER_HEALTH_NOT_OK",
        "ADAPTER_IDENTITY_MISMATCH",
    ):
        assert error_class in helper
    assert "Adapter port $Port identity mismatch" not in ensure
    assert "ADAPTER_UNKNOWN_PROCESS" in ensure
    assert "Invoke-AdapterHealthProbe" in ensure
    assert "-ExpectedSourceCommit $expectedSourceCommit" in ensure
    assert "AdapterTransient" in helper
    assert "$attempt -ge $maxAttempts" in helper


def test_health_probe_and_ensure_scripts_do_not_contain_secret_material():
    combined = _read(HEALTH_PROBE) + _read(ENSURE_ADAPTER)
    for forbidden in ("SecureStringToBSTR", "PtrToStringBSTR", "password: "):
        assert forbidden.lower() not in combined.lower()


def test_launcher_does_not_contain_secret_material_or_dated_runtime_paths():
    combined = _read(LAUNCHER) + _read(BOOTSTRAP) + _read(CONTRACT)
    assert "SecureStringToBSTR" not in combined
    assert "PtrToStringBSTR" not in combined
    assert "adapter-rebuild-" not in combined
    assert "Smart-Rice-Source-" not in combined
    assert "password: " not in combined.lower()
