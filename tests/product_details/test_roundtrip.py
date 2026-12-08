from __future__ import annotations

import copy
import json

import pytest

from tests.product_details.conftest import load_json
from tests.product_details.fixture_builder import RETAILERS, build_snapshot
from validators.product_details import (
    canonical_json,
    compute_snapshot_hash,
    normalize_snapshot,
    validate_snapshot,
)


def test_roundtrip_static_fixtures(valid_fixture_paths):
    for path in valid_fixture_paths:
        original = load_json(path)
        validate_snapshot(original)

        normalized = normalize_snapshot(original)
        validate_snapshot(normalized)

        serialized = json.dumps(normalized, ensure_ascii=False, indent=2)
        reloaded = json.loads(serialized)
        validate_snapshot(reloaded)

        assert canonical_json(reloaded) == canonical_json(original)
        assert reloaded["evidence"] == original["evidence"]
        assert (
            reloaded["retailer_payload"]["source_record"]
            == original["retailer_payload"]["source_record"]
        )
        assert (
            reloaded["price_observations"] == original["price_observations"]
        )
        assert (
            reloaded["condition_evidence"] == original["condition_evidence"]
        )
        assert reloaded["assets"] == original["assets"]


@pytest.mark.parametrize("retailer_key", sorted(RETAILERS))
def test_roundtrip_all_retailers(retailer_key):
    original = build_snapshot(retailer_key)
    normalized = normalize_snapshot(original)
    once_more = normalize_snapshot(normalized)
    assert canonical_json(normalized) == canonical_json(original)
    assert canonical_json(once_more) == canonical_json(normalized)


def test_normalization_is_stable_for_missing_external_id():
    original = build_snapshot("magnit", "missing_external_id")
    normalized = normalize_snapshot(original)
    assert normalized["identity"]["external_product_id"] is None
    assert normalized["identity"]["identity_status"] == "unresolved"
    assert canonical_json(normalized) == canonical_json(original)


def test_hash_does_not_include_itself():
    snapshot = build_snapshot("globus")
    first = compute_snapshot_hash(snapshot)
    snapshot["integrity"]["snapshot_hash"] = "sha256:" + "0" * 64
    assert compute_snapshot_hash(snapshot) == first


def test_hash_changes_when_evidence_changes():
    snapshot = build_snapshot("globus")
    before = compute_snapshot_hash(snapshot)
    snapshot["evidence"][0]["raw_value"] += " changed"
    after = compute_snapshot_hash(snapshot)
    assert after != before


def test_normalization_does_not_drop_ids_or_leading_zeros():
    snapshot = build_snapshot("globus")
    assert snapshot["identity"]["external_product_id"] == "000000000000746791_ST"
    normalized = normalize_snapshot(snapshot)
    assert (
        normalized["identity"]["external_product_id"]
        == "000000000000746791_ST"
    )
    assert normalized["identity"]["id_value_type"] == "string"


def test_numeric_id_stays_integer_through_roundtrip():
    snapshot = build_snapshot("chizhik")
    assert type(snapshot["identity"]["external_product_id"]) is int
    normalized = normalize_snapshot(snapshot)
    assert type(normalized["identity"]["external_product_id"]) is int
    assert normalized["identity"]["id_value_type"] == "integer"
