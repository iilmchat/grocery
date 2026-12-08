from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.product_details.conftest import load_json
from tests.product_details.fixture_builder import (
    RETAILERS,
    VALID_VARIANTS,
    build_blocked_snapshot,
    build_snapshot,
)
from validators.product_details import (
    REGISTRY_META,
    load_and_validate,
    new_snapshot_id,
    schema_version_major,
    validate_snapshot,
)


def test_registry_lists_nine_canonical_retailers():
    assert set(REGISTRY_META["canonical_retailer_keys"]) == set(RETAILERS)
    assert len(REGISTRY_META["canonical_retailer_keys"]) == 9
    assert REGISTRY_META["retailer_aliases"]["5ka"] == "pyaterochka"
    assert REGISTRY_META["retailer_aliases"]["verno"] == "verny"


def test_static_valid_fixtures(valid_fixture_paths):
    assert valid_fixture_paths, "valid fixtures are missing"
    for path in valid_fixture_paths:
        snapshot = load_and_validate(path)
        assert snapshot["schema_version"] == "1.0.0"


def test_static_fixtures_cover_all_retailers(valid_fixture_paths):
    seen = set()
    for path in valid_fixture_paths:
        snapshot = load_json(path)
        seen.add(snapshot["retailer_key"])
    assert seen == set(RETAILERS)


@pytest.mark.parametrize("retailer_key", sorted(RETAILERS))
def test_each_retailer_has_full_card(retailer_key):
    snapshot = build_snapshot(retailer_key, "full")
    validate_snapshot(snapshot)
    assert snapshot["collection_status"] == "success"
    assert snapshot["retailer_payload"]["retailer_key"] == retailer_key
    assert snapshot["identity"]["retailer_key"] == retailer_key
    assert snapshot["source"]["retailer_key"] == retailer_key


@pytest.mark.parametrize("retailer_key", sorted(RETAILERS))
@pytest.mark.parametrize("variant", VALID_VARIANTS)
def test_all_positive_scenarios_for_all_retailers(retailer_key, variant):
    snapshot = build_snapshot(retailer_key, variant)
    validate_snapshot(snapshot)
    if variant == "missing_external_id":
        assert snapshot["identity"]["external_product_id"] is None
        assert snapshot["identity"]["identity_status"] == "unresolved"
        assert snapshot["collection_status"] == "identity_unresolved"
    if variant == "partial":
        assert snapshot["collection_status"] == "partial"
        assert any(
            d["severity"] == "warning" for d in snapshot["diagnostics"]
        )
    if variant == "no_image":
        assert snapshot["assets"]["state"] == "missing_in_source"
        assert snapshot["assets"]["images"] == []
    if variant == "no_composition":
        assert snapshot["product"]["composition"]["state"] == "missing_in_source"
    if variant == "no_current_price":
        assert all(
            price["price_role"] != "current"
            for price in snapshot["price_observations"]
        )
    if variant == "multiple_prices":
        roles = {price["price_role"] for price in snapshot["price_observations"]}
        assert {"regular", "current", "promo", "loyalty", "unit_price", "bundle", "subscription"} <= roles
    if variant == "promo_conditions":
        statuses = {
            condition["association_status"]
            for condition in snapshot["condition_evidence"]
        }
        assert "linked" in statuses
        assert "ambiguous" in statuses
    if variant == "gallery":
        assert len(snapshot["assets"]["images"]) >= 4
        assert snapshot["assets"]["images"][0]["role"] == "primary"


def test_missing_composition_is_not_an_empty_string():
    snapshot = build_snapshot("dixy", "no_composition")
    composition = snapshot["product"]["composition"]
    assert composition == {"state": "missing_in_source"}
    assert "value" not in composition


def test_missing_external_id_does_not_fall_back_to_name_or_url():
    snapshot = build_snapshot("magnit", "missing_external_id")
    identity = snapshot["identity"]
    assert identity["external_product_id"] is None
    assert identity["identity_status"] == "unresolved"
    assert identity["source_url"]
    assert snapshot["product"]["name"]
    assert snapshot["collection_status"] == "identity_unresolved"


def test_failed_collection_snapshot_may_have_no_product():
    from validators.product_details import seal_snapshot

    snapshot = build_snapshot("globus")
    snapshot["product"] = None
    snapshot["collection_status"] = "not_found"
    snapshot["diagnostics"] = [
        {
            "code": "SOURCE_NOT_FOUND",
            "severity": "error",
            "message": "The product page returned 404.",
            "field": "$.source.source_url",
            "source_locator": {
                "kind": "url_path",
                "locator": "product URL",
            },
            "evidence_refs": [],
        }
    ]
    seal_snapshot(snapshot)
    validate_snapshot(snapshot)
    assert snapshot["product"] is None


def test_static_blocked_fixture_has_no_fake_product_data():
    from tests.product_details.conftest import VALID_DIR

    snapshot = load_and_validate(VALID_DIR / "blocked_access.json")
    assert snapshot["collection_status"] == "blocked"
    assert snapshot["product"] is None
    assert snapshot["price_observations"] == []
    assert snapshot["condition_evidence"] == []
    assert snapshot["assets"]["images"] == []
    assert snapshot["availability"]["status"] == "not_extracted"
    assert snapshot["identity"]["external_product_id"] is None
    assert any(
        diagnostic["severity"] == "error"
        and diagnostic["code"] == "ACCESS_BLOCKED"
        for diagnostic in snapshot["diagnostics"]
    )


def test_blocked_builder_matches_static_fixture():
    from tests.product_details.conftest import VALID_DIR

    built = build_blocked_snapshot("globus")
    static = load_json(VALID_DIR / "blocked_access.json")
    assert built == static


def test_declared_identity_fixture():
    from tests.product_details.conftest import VALID_DIR

    snapshot = load_and_validate(VALID_DIR / "dixy_declared.json")
    assert snapshot["identity"]["identity_status"] == "declared"
    assert snapshot["collection_status"] == "success"
    assert snapshot["retailer_payload"]["source_record"]["product_id"] == (
        snapshot["identity"]["external_product_id"]
    )


def test_recovered_identity_is_not_presented_as_declared_product_id():
    from tests.product_details.conftest import VALID_DIR

    snapshot = load_and_validate(VALID_DIR / "dixy_recovered_from_url.json")
    identity = snapshot["identity"]
    source_record = snapshot["retailer_payload"]["source_record"]
    assert identity["identity_status"] == "recovered_from_url"
    assert snapshot["collection_status"] == "partial"
    assert identity["external_product_id"] is not None
    assert source_record.get("product_id") is None
    assert source_record.get("sku") is None
    assert any(
        evidence["locator"]["kind"] == "url_path"
        for evidence in identity["identity_evidence"]
    )


def test_unresolved_identity_fixture():
    from tests.product_details.conftest import VALID_DIR

    snapshot = load_and_validate(VALID_DIR / "dixy_unresolved.json")
    assert snapshot["identity"]["identity_status"] == "unresolved"
    assert snapshot["identity"]["external_product_id"] is None
    assert snapshot["collection_status"] == "identity_unresolved"


def test_price_range_one_sided_and_null_validate():
    from tests.product_details.conftest import VALID_DIR

    one_sided = load_and_validate(VALID_DIR / "dixy_range_one_sided.json")
    block = one_sided["retailer_payload"]["price_range_as_collected"]
    assert block["min"] is not None
    assert block["max"] is None

    null_range = load_and_validate(VALID_DIR / "dixy_range_null.json")
    assert null_range["retailer_payload"]["price_range_as_collected"] is None


def test_chizhik_loyalty_points_are_not_a_price():
    snapshot = build_snapshot("chizhik")
    validate_snapshot(snapshot)
    assert snapshot["retailer_payload"]["orange_loyalty_points"] == 70
    for observation in snapshot["price_observations"]:
        assert "orange_loyalty_points" not in observation
        assert observation.get("price_role") != "loyalty"


def test_new_snapshot_id_is_random_uuid4():
    import re

    pattern = re.compile(
        r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
    )
    first = new_snapshot_id()
    second = new_snapshot_id()
    assert pattern.fullmatch(first)
    assert pattern.fullmatch(second)
    assert first != second


def test_schema_version_major_helper():
    assert schema_version_major("1.0.0") == "1"
    assert schema_version_major("1.4.2-rc.1") == "1"
    assert schema_version_major("2.0.0") == "2"
    assert schema_version_major("1.0") is None
    assert schema_version_major("01.0.0") is None
    assert schema_version_major("not-a-version") is None
