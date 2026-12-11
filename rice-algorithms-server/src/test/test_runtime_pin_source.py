import json
import re
from pathlib import Path

from service import canonical_algorithm_client, scientific_validity
from service.runtime_pins import CANONICAL_RUNTIME_PINS, PIN_SOURCE_PATH


PROJECT_ROOT = Path(__file__).resolve().parents[3]


def test_active_pins_are_complete_and_consumed_by_adapter_and_validity():
    services = CANONICAL_RUNTIME_PINS["services"]
    mapping = {"cultivation": "cultivation", "rgb": "rgb", "uav": "m3m", "satellite": "satellite"}
    for adapter_name, pin_name in mapping.items():
        pin = services[pin_name]
        assert re.fullmatch(r"[0-9a-f]{40}", pin["sourceCommit"])
        assert re.fullmatch(r"[0-9a-f]{64}", pin["manifestFingerprint"])
        contract = canonical_algorithm_client.CANONICAL_CONTRACTS[adapter_name]
        assert contract["expected_source_commit"] == pin["sourceCommit"]
        assert contract["manifest_fingerprint"] == pin["manifestFingerprint"]
        assert scientific_validity.CURRENT_ALGORITHM_SOURCE_COMMITS[adapter_name] == pin["sourceCommit"]


def test_phenology_is_explicitly_unconsumed_and_has_no_invented_pin():
    phenology = CANONICAL_RUNTIME_PINS["services"]["phenology"]
    assert phenology["integrationStatus"] == "NOT_APPLICABLE"
    assert phenology["sourceCommit"] is None
    assert phenology["manifestFingerprint"] is None


def test_identity_owners_do_not_duplicate_sha_literals_outside_pin_source():
    owners = (
        PROJECT_ROOT / "scripts" / "canonical-local-runtime-contract.psd1",
        PROJECT_ROOT / "scripts" / "adapter-local-runtime-contract.psd1",
        PROJECT_ROOT / "rice-algorithms-server" / "src" / "service" / "canonical_algorithm_client.py",
        PROJECT_ROOT / "rice-algorithms-server" / "src" / "service" / "scientific_validity.py",
    )
    active_literals = {
        value
        for name in ("cultivation", "m3m", "rgb", "satellite")
        for value in (
            CANONICAL_RUNTIME_PINS["services"][name]["sourceCommit"],
            CANONICAL_RUNTIME_PINS["services"][name]["manifestFingerprint"],
        )
    }
    for path in owners:
        text = path.read_text(encoding="utf-8")
        assert all(value not in text for value in active_literals), path
    assert PIN_SOURCE_PATH == PROJECT_ROOT / "rice-algorithms-server" / "config" / "canonical-runtime-pins.json"
    assert json.loads(PIN_SOURCE_PATH.read_text(encoding="utf-8")) == CANONICAL_RUNTIME_PINS
