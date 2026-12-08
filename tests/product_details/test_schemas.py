from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

CONTRACT_DIR = (
    Path(__file__).resolve().parents[2]
    / "contracts"
    / "product_details"
    / "v1"
)


@pytest.mark.parametrize(
    "path", sorted(CONTRACT_DIR.rglob("*.schema.json")), ids=lambda p: p.name
)
def test_schema_is_valid_draft_2020_12(path):
    schema = json.loads(path.read_text(encoding="utf-8"))
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    Draft202012Validator.check_schema(schema)


def test_registry_matches_schema_files():
    registry = json.loads((CONTRACT_DIR / "registry.json").read_text(encoding="utf-8"))
    assert registry["contract"] == "grocery.product-details"
    assert registry["schema_version"] == "1.0.0"
    assert len(registry["canonical_retailer_keys"]) == 9
    for key, relative in registry["retailer_contracts"].items():
        assert key in registry["canonical_retailer_keys"]
        assert (CONTRACT_DIR / relative).exists()


def test_registry_declares_supported_schema_versions():
    registry = json.loads((CONTRACT_DIR / "registry.json").read_text(encoding="utf-8"))
    assert registry["supported_schema_versions"] == ["1.0.0"]
    assert registry["supported_schema_majors"] == ["1"]
    assert registry["snapshot_id_policy"] == "uuid4"


def test_validator_supported_versions_match_registry():
    from validators.product_details import (
        SUPPORTED_SCHEMA_MAJORS,
        SUPPORTED_SCHEMA_VERSIONS,
    )

    registry = json.loads((CONTRACT_DIR / "registry.json").read_text(encoding="utf-8"))
    assert list(SUPPORTED_SCHEMA_VERSIONS) == registry["supported_schema_versions"]
    assert list(SUPPORTED_SCHEMA_MAJORS) == registry["supported_schema_majors"]
    for version in SUPPORTED_SCHEMA_VERSIONS:
        assert version.split(".", 1)[0] in SUPPORTED_SCHEMA_MAJORS
