from __future__ import annotations

import copy

import pytest

from tests.product_details.fixture_builder import build_invalid_snapshot, build_snapshot
from validators.product_details import (
    ContractValidationError,
    load_and_validate,
    resolve_retailer_key,
    seal_snapshot,
    validate_snapshot,
)

EXPECTED = {
    "unknown_retailer": "retailer_key",
    "wrong_schema_version": "schema_version",
    "wrong_contract": "contract",
    "invalid_external_id_type": "id_value_type",
    "invalid_url": "source_url",
    "wrong_currency": "currency",
    "negative_price": "value",
    "non_numeric_price": "value",
    "naive_timestamp": "collected_at",
    "ambiguous_condition_link": "PRICE_CONDITION_BACKLINK",
    "duplicate_image_id": "ASSET_ID_DUPLICATE",
    "duplicate_image_position": "ASSET_POSITION_DUPLICATE",
    "incompatible_payload": "retailer_payload",
    "bool_as_integer": "stock_limit",
    "numeric_id_silently_stringified": "id_value_type",
    "price_range_reversed": "PRICE_RANGE_ORDER",
    "recovered_identity_conflict": "IDENTITY_CONFLICT",
    "recovered_id_as_declared": "IDENTITY_RECOVERED_AS_DECLARED",
    "recovered_without_url_evidence": "IDENTITY_URL_EVIDENCE",
    "recovered_invalid_url": "source_url",
    "invalid_snapshot_id": "snapshot_id",
    "invalid_schema_version_semver": "schema_version",
    "missing_schema_version": "schema_version",
    "unsupported_schema_major": "schema_version",
    "corrupted_json": "invalid JSON",
}


@pytest.mark.parametrize("kind", sorted(EXPECTED))
def test_static_invalid_fixture_rejected(kind, invalid_fixture_paths):
    path = next(p for p in invalid_fixture_paths if p.stem == kind)
    with pytest.raises(ContractValidationError) as excinfo:
        load_and_validate(path)
    assert EXPECTED[kind].lower() in str(excinfo.value).lower()


def test_boolean_is_not_accepted_as_integer():
    snapshot = build_invalid_snapshot("bool_as_integer")
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    message = str(excinfo.value)
    assert "stock_limit" in message
    assert "integer" in message


def test_numeric_product_id_is_not_silently_stringified():
    snapshot = build_invalid_snapshot("numeric_id_silently_stringified")
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "id_value_type" in str(excinfo.value)


def test_alias_is_not_silently_canonicalized():
    with pytest.raises(ContractValidationError) as excinfo:
        resolve_retailer_key("5ka")
    assert "not canonical" in str(excinfo.value)
    assert resolve_retailer_key("5ka", allow_alias=True) == "pyaterochka"


def test_https_url_with_foreign_domain_rejected():
    snapshot = build_snapshot("globus")
    url = "https://evil.example/product/1"
    snapshot["source"]["source_url"] = url
    snapshot["identity"]["source_url"] = url
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "URL_DOMAIN" in str(excinfo.value)


def test_url_with_credentials_rejected():
    snapshot = build_snapshot("globus")
    url = "https://user:password@online.globus.ru/products/1/"
    snapshot["source"]["source_url"] = url
    snapshot["identity"]["source_url"] = url
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "credentials" in str(excinfo.value).lower()


def test_secret_like_key_rejected():
    snapshot = build_snapshot("globus")
    snapshot["retailer_payload"]["source_record"]["delivery_token"] = "secret-value"
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "SECRET_FORBIDDEN" in str(excinfo.value)


def test_secret_like_value_rejected():
    snapshot = build_snapshot("globus")
    snapshot["evidence"][0]["raw_value"] = "Authorization: Bearer abcdefghijklmnop"
    snapshot["evidence"][0]["content_hash"] = (
        "sha256:"
        + __import__("hashlib").sha256(
            snapshot["evidence"][0]["raw_value"].encode("utf-8")
        ).hexdigest()
    )
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "SECRET_FORBIDDEN" in str(excinfo.value)


def test_invalid_gtin_checksum():
    snapshot = build_snapshot("tvoydom")
    snapshot["identity"]["gtin"]["value"] = "4601234567890"
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "GTIN_CHECKSUM" in str(excinfo.value)


def test_linked_condition_requires_matching_condition():
    snapshot = build_snapshot("globus")
    snapshot["price_observations"][0]["association_status"] = "linked"
    snapshot["price_observations"][0]["condition_ref"] = "cond_missing"
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "PRICE_CONDITION_UNKNOWN" in str(excinfo.value)


def test_unlinked_price_must_not_have_condition_ref():
    snapshot = build_snapshot("globus")
    snapshot["price_observations"][0]["condition_ref"] = "cond_loyalty"
    snapshot["price_observations"][0]["association_status"] = "unlinked"
    # Keep the condition valid; the price itself must be rejected.
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "condition_ref" in str(excinfo.value)


def test_condition_link_is_bidirectional():
    snapshot = build_snapshot("globus")
    condition = snapshot["condition_evidence"][0]
    condition["linked_observation_ids"] = ["po_current"]
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "CONDITION_OBSERVATION_BACKLINK" in str(excinfo.value)


def test_partial_requires_warning():
    snapshot = build_snapshot("globus", "partial")
    snapshot["diagnostics"] = []
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "STATUS_PARTIAL" in str(excinfo.value)


def test_success_cannot_have_warning():
    snapshot = build_snapshot("globus")
    snapshot["diagnostics"] = [
        {
            "code": "SOME_WARNING",
            "severity": "warning",
            "message": "partial data hidden as success",
        }
    ]
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "STATUS_NOT_SUCCESS" in str(excinfo.value)


def test_source_record_hash_is_verified():
    snapshot = build_snapshot("globus")
    snapshot["retailer_payload"]["source_record"]["price"] = 1
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "CATALOG_RECORD_HASH" in str(excinfo.value)


def test_image_order_is_checked():
    snapshot = build_snapshot("globus")
    images = snapshot["assets"]["images"]
    images[1]["position"], images[2]["position"] = 3, 2
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "ASSET_POSITION_ORDER" in str(excinfo.value)


def test_validity_interval_must_be_ordered():
    snapshot = build_snapshot("globus")
    snapshot["price_observations"][0]["validity"] = {
        "from": "2026-12-10T00:00:00+00:00",
        "to": "2026-12-01T00:00:00+00:00",
    }
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "VALIDITY_INTERVAL" in str(excinfo.value)


def test_more_than_one_primary_image_rejected():
    snapshot = build_snapshot("globus")
    snapshot["assets"]["images"][1]["role"] = "primary"
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "ASSET_PRIMARY_COUNT" in str(excinfo.value)


def test_wrong_retailer_payload_rejected():
    snapshot = build_snapshot("globus")
    snapshot["retailer_key"] = "chizhik"
    snapshot["identity"]["retailer_key"] = "chizhik"
    snapshot["source"]["retailer_key"] = "chizhik"
    snapshot["retailer_payload"]["retailer_key"] = "chizhik"
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "plu" in str(excinfo.value).lower()


def test_success_without_product_rejected():
    snapshot = build_snapshot("globus")
    snapshot["product"] = None
    snapshot["collection_status"] = "success"
    snapshot["diagnostics"] = []
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "PRODUCT_REQUIRED" in str(excinfo.value)


def test_conflicted_status_requires_two_candidates():
    snapshot = build_snapshot("dixy")
    snapshot["identity"]["identity_status"] = "conflicted"
    snapshot["identity"]["additional_ids"] = []
    snapshot["collection_status"] = "parse_error"
    snapshot["diagnostics"] = [
        {
            "code": "IDENTITY_CONFLICT",
            "severity": "error",
            "message": "Identifiers disagree.",
        }
    ]
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "IDENTITY_CONFLICT" in str(excinfo.value)


def test_gtin_in_additional_ids_is_an_unverified_candidate():
    # ADR-5: only identity.gtin is validated.  additional_ids may carry raw,
    # unverified candidates and must not be auto-merged into identity.
    snapshot = build_snapshot("tvoydom")
    snapshot["identity"]["additional_ids"].append(
        {
            "kind": "gtin",
            "value": "4601234567890",
            "value_type": "string",
            "source_locator": {
                "kind": "api_field",
                "locator": "barcodes[1]",
            },
        }
    )
    seal_snapshot(snapshot)
    validate_snapshot(snapshot)


def test_retailer_barcodes_are_unverified_candidates():
    # The schema checks the digit shape, but ADR-5 deliberately does not run
    # the GS1 check digit on retailer barcodes or merge them into identity.
    snapshot = build_snapshot("tvoydom")
    snapshot["retailer_payload"]["barcodes"] = ["4601234567890"]
    seal_snapshot(snapshot)
    validate_snapshot(snapshot)


def test_supported_same_major_version_if_registry_allows(monkeypatch):
    import validators.product_details as product_details

    monkeypatch.setattr(
        product_details, "SUPPORTED_SCHEMA_VERSIONS", ("1.0.0", "1.1.0")
    )
    monkeypatch.setattr(product_details, "SUPPORTED_SCHEMA_MAJORS", ("1",))
    snapshot = build_snapshot("globus")
    snapshot["schema_version"] = "1.1.0"
    seal_snapshot(snapshot)
    validate_snapshot(snapshot)


def test_unlisted_same_major_version_rejected():
    snapshot = build_snapshot("globus")
    snapshot["schema_version"] = "1.1.0"
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    assert "schema_version" in str(excinfo.value).lower()


def test_snapshot_id_must_not_be_the_content_hash():
    snapshot = build_snapshot("globus")
    hash_body = snapshot["integrity"]["snapshot_hash"].removeprefix("sha256:")
    snapshot["snapshot_id"] = hash_body
    seal_snapshot(snapshot)
    with pytest.raises(ContractValidationError) as excinfo:
        validate_snapshot(snapshot)
    message = str(excinfo.value)
    assert "snapshot_id" in message
    assert "SCHEMA" in message
