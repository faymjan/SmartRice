from common.app_cache import MemoryAppCache
from common.task_progress_store import TaskProgressStore
from service import rgb_progress_store, satellite_progress_store, uav_progress_store


def test_task_domains_have_disjoint_progress_key_namespaces():
    prefixes = {
        rgb_progress_store.KEY_PREFIX,
        satellite_progress_store.KEY_PREFIX,
        uav_progress_store.KEY_PREFIX,
    }
    assert len(prefixes) == 3
    assert all(prefix.endswith(":progress:") for prefix in prefixes)


def test_same_task_identity_cannot_cross_contaminate_domains():
    cache = MemoryAppCache(default_ttl_seconds=3600)
    stores = [
        TaskProgressStore(cache, key_prefix=prefix, ttl_seconds=3600, max_logs_per_task=20)
        for prefix in (
            rgb_progress_store.KEY_PREFIX,
            satellite_progress_store.KEY_PREFIX,
            uav_progress_store.KEY_PREFIX,
        )
    ]

    for store in stores:
        store._save("same-id", {"domain": store.progress_key("")})

    values = [store.get("same-id")["domain"] for store in stores]
    assert len(set(values)) == 3
