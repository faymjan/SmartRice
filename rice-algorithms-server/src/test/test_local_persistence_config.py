from __future__ import annotations

from config.application_settings import DataSourceSettings


def test_component_datasource_builds_asyncpg_url_for_local_persistence() -> None:
    settings = DataSourceSettings(
        url="",
        username="postgres",
        password="test-only password",
        driver="asyncpg",
        host="127.0.0.1",
        port=5432,
        database="smart-rice-cultivation-management-cloud-service-platform",
    )

    url = settings.compose_url(async_driver=True)

    assert url.startswith("postgresql+asyncpg://postgres:test-only+password@127.0.0.1:5432/")
    assert "jdbc:" not in url


def test_direct_postgresql_url_is_normalized_for_asyncpg() -> None:
    settings = DataSourceSettings(
        url="postgresql://user:password@127.0.0.1:5432/local_database"
    )

    assert settings.compose_url(async_driver=True) == (
        "postgresql+asyncpg://user:password@127.0.0.1:5432/local_database"
    )
