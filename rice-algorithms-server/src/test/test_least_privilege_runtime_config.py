from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def test_normal_smart_rice_runtimes_use_application_role():
    backend = (
        PROJECT_ROOT
        / "server"
        / "smart-rice-server"
        / "src"
        / "main"
        / "resources"
        / "application.yml"
    ).read_text(encoding="utf-8")
    adapter = (PROJECT_ROOT / "rice-algorithms-server" / "application.yml").read_text(
        encoding="utf-8"
    )
    launcher = (PROJECT_ROOT / "SMART_RICE_START_LOCAL_SECURE.ps1").read_text(
        encoding="utf-8"
    )
    adapter_launcher = (
        PROJECT_ROOT / "rice-algorithms-server" / "scripts" / "run.ps1"
    ).read_text(encoding="utf-8")

    assert "username: ${SMART_RICE_DB_USER:smart_rice_app}" in backend
    assert "username: smart_rice_app" in adapter
    assert "SetEnvironmentVariable('SMART_RICE_DB_USER', 'smart_rice_app'" in launcher
    assert 'SetEnvironmentVariable($AdapterDbUserVariable, "smart_rice_app"' in adapter_launcher


def test_admin_tools_use_separate_durable_credential_alias():
    migration = (PROJECT_ROOT / "scripts" / "apply-smart-rice-migrations.ps1").read_text(
        encoding="utf-8"
    )
    cleanup = (PROJECT_ROOT / "scripts" / "cleanup-test-only-data.ps1").read_text(
        encoding="utf-8"
    )

    assert "SMART_RICE_DB_ADMIN_PASSWORD" in migration
    assert "SMART_RICE_DB_ADMIN_PASSWORD" in cleanup
    assert "SMART_RICE_DB_PASSWORD.dpapi.clixml' -Required $true" not in migration
