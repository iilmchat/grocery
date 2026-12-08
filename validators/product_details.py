"""Validator for the Grocery product details snapshot contract v1.

The validator has two deliberately separate stages:

1. JSON Schema validation (Draft 2020-12, custom type checker that rejects
   booleans in integer/number positions, ``format`` checks).
2. Semantic checks that JSON Schema cannot express cleanly: canonical retailer
   keys, URL domains, timezone-aware timestamps, money, ID type preservation,
   price/condition link integrity, image ordering, provenance hashes, secret
   leakage, and collection status/diagnostics consistency.

Invalid data is rejected; it is never coerced or silently repaired.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable, Iterator
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.validators import extend
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

from validators.identifiers import (
    GTIN_FORMAT_LENGTHS,
    is_valid_gtin,
)

CONTRACT_ID = "grocery.product-details"
SCHEMA_VERSION = "1.0.0"
HASH_PREFIX = "sha256:"
CANONICALIZATION = "grocery-json-c14n-v1"
EXCLUDED_PATHS = ["$.integrity.snapshot_hash"]

CONTRACT_DIR = (
    Path(__file__).resolve().parent.parent
    / "contracts"
    / "product_details"
    / "v1"
)
REGISTRY_FILE = CONTRACT_DIR / "registry.json"

_DATETIME_KEYS = {"collected_at", "fetched_at", "from", "to", "ends_at"}
_PRICE_ROLES_WITH_UNIT = {"unit_price"}
_SEMVER_RE = re.compile(
    r"^(0|[1-9][0-9]*)\."
    r"(0|[1-9][0-9]*)\."
    r"(0|[1-9][0-9]*)"
    r"(?:-[0-9A-Za-z.-]+)?"
    r"(?:\+[0-9A-Za-z.-]+)?$"
)
_SECRET_KEY_RE = re.compile(
    r"(?i)(^|_)(cookies?|set_cookie|authorization|auth|token|access_token|"
    r"refresh_token|password|passwd|secret|api_key|apikey|session|"
    r"phone|email|email_address)$"
)
_SECRET_VALUE_RE = re.compile(
    r"(?i)(bearer\s+[a-z0-9._~+/=-]{12,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|"
    r"(?:password|passwd|secret|token)\s*=\s*\S{6,}|"
    r"(?:cookie|set-cookie)\s*:|"
    r"(?:sessionid|phpsessid|jsessionid|csrftoken|xsrf-token)\s*[=:])"
)


class ContractValidationError(ValueError):
    """Raised when a snapshot violates the contract."""

    def __init__(self, messages: Iterable[str], *, stage: str = "schema") -> None:
        self.messages = list(messages)
        self.stage = stage
        super().__init__("\n".join(self.messages))

    def __str__(self) -> str:
        return f"{self.stage} validation failed:\n" + "\n".join(self.messages)


def _load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def _load_registry() -> dict[str, Any]:
    return _load_json(REGISTRY_FILE)


def _build_schema_registry() -> tuple[dict[str, Any], Registry]:
    registry_meta = _load_registry()
    schema_paths = [CONTRACT_DIR / registry_meta["common"]]
    schema_paths.append(CONTRACT_DIR / registry_meta["envelope"])
    schema_paths.extend(
        CONTRACT_DIR / rel for rel in registry_meta["retailer_contracts"].values()
    )

    resources: list[tuple[str, Resource]] = []
    for path in schema_paths:
        contents = _load_json(path)
        resource = Resource.from_contents(
            contents, default_specification=DRAFT202012
        )
        resources.append((contents["$id"], resource))
    return registry_meta, Registry().with_resources(resources)


REGISTRY_META, SCHEMA_REGISTRY = _build_schema_registry()
ENVELOPE_SCHEMA = _load_json(CONTRACT_DIR / REGISTRY_META["envelope"])

SUPPORTED_SCHEMA_VERSIONS: tuple[str, ...] = tuple(
    REGISTRY_META.get("supported_schema_versions", [SCHEMA_VERSION])
)
SUPPORTED_SCHEMA_MAJORS: tuple[str, ...] = tuple(
    REGISTRY_META.get(
        "supported_schema_majors",
        sorted({version.split(".", 1)[0] for version in SUPPORTED_SCHEMA_VERSIONS}),
    )
)

_FORMAT_CHECKER = FormatChecker()


@_FORMAT_CHECKER.checks("date-time", raises=ValueError)
def _format_datetime_timezone(value: object) -> bool:
    """RFC 3339 date-time with an explicit timezone offset."""
    if not isinstance(value, str):
        return True
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("timestamp must include a timezone offset")
    return True


_TYPE_CHECKER = Draft202012Validator.TYPE_CHECKER.redefine(
    "integer",
    lambda checker, instance: isinstance(instance, int)
    and not isinstance(instance, bool),
).redefine(
    "number",
    lambda checker, instance: isinstance(instance, (int, float))
    and not isinstance(instance, bool),
)

_STRICT_VALIDATOR_CLASS = extend(
    Draft202012Validator,
    type_checker=_TYPE_CHECKER,
)

_VALIDATOR = _STRICT_VALIDATOR_CLASS(
    ENVELOPE_SCHEMA,
    registry=SCHEMA_REGISTRY,
    format_checker=_FORMAT_CHECKER,
)


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------


def canonical_json(value: Any) -> str:
    """Canonical serialization used by every hash in this contract.

    Algorithm ``grocery-json-c14n-v1``:
      * UTF-8;
      * object keys sorted recursively (Unicode code point order);
      * separators ``,`` and ``:`` without spaces;
      * ``ensure_ascii=False``;
      * JSON null/true/false, numbers and strings as produced by Python json.
    """

    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )


def _hash_json(value: Any) -> str:
    return HASH_PREFIX + hashlib.sha256(
        canonical_json(value).encode("utf-8")
    ).hexdigest()


def _hash_text(value: str) -> str:
    return HASH_PREFIX + hashlib.sha256(value.encode("utf-8")).hexdigest()


def compute_snapshot_hash(snapshot: dict[str, Any]) -> str:
    """Hash a snapshot without hashing the hash field itself."""

    payload = copy.deepcopy(snapshot)
    integrity = payload.get("integrity")
    if isinstance(integrity, dict):
        integrity.pop("snapshot_hash", None)
    return _hash_json(payload)


def compute_catalog_record_hash(record: Any) -> str:
    """Hash an upstream catalog record using the same canonical JSON rules."""

    return _hash_json(record)


def seal_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Write/normalize the integrity block and return the same object."""

    integrity = snapshot.setdefault("integrity", {})
    if not isinstance(integrity, dict):
        raise ContractValidationError(
            ["[SEMANTIC] $.integrity must be an object"],
            stage="semantic",
        )
    integrity["hash_algorithm"] = "sha256"
    integrity["canonicalization"] = CANONICALIZATION
    integrity["excluded_paths"] = list(EXCLUDED_PATHS)
    integrity["snapshot_hash"] = compute_snapshot_hash(snapshot)
    return snapshot


def new_snapshot_id() -> str:
    """Return a new random UUIDv4 for one collection attempt.

    ``snapshot_id`` identifies the event (ADR-6), not the content.  A retry
    must call this again even when the resulting snapshot is identical.
    """

    return str(uuid.uuid4())


def schema_version_major(version: str) -> str | None:
    """Return the MAJOR component of a SemVer string, or ``None``."""

    if not isinstance(version, str) or not _SEMVER_RE.fullmatch(version):
        return None
    return version.split(".", 1)[0]


def resolve_retailer_key(key: str, *, allow_alias: bool = False) -> str:
    """Return the canonical retailer key.

    Aliases (``5ka``, ``verno``, ``x5``) are never accepted silently; callers
    must opt in explicitly.
    """

    canonical = REGISTRY_META["canonical_retailer_keys"]
    if key in canonical:
        return key
    aliases = REGISTRY_META.get("retailer_aliases", {})
    if allow_alias and key in aliases:
        return aliases[key]
    if key in aliases:
        raise ContractValidationError(
            [
                f"[SEMANTIC] $.retailer_key: alias '{key}' is not canonical; "
                f"use '{aliases[key]}'"
            ],
            stage="semantic",
        )
    raise ContractValidationError(
        [f"[SEMANTIC] $.retailer_key: unknown retailer '{key}'"],
        stage="semantic",
    )


def _sort_json(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _sort_json(value[key]) for key in sorted(value)}
    if isinstance(value, list):
        return [_sort_json(item) for item in value]
    return value


def normalize_snapshot(
    snapshot: dict[str, Any],
    *,
    validate: bool = True,
    seal: bool = True,
) -> dict[str, Any]:
    """Return a deterministic normalized representation without dropping data.

    Normalization sorts object keys and recomputes the snapshot hash. It never
    changes values, strips evidence, or converts identifiers/money.
    """

    if validate:
        validate_snapshot(snapshot)
    normalized = _sort_json(copy.deepcopy(snapshot))
    if seal and "integrity" in normalized:
        seal_snapshot(normalized)
    if validate:
        validate_snapshot(normalized)
    return normalized


def load_and_validate(
    path: str | Path,
    *,
    retailer_key: str | None = None,
    verify_hash: bool = True,
) -> dict[str, Any]:
    path = Path(path)
    try:
        with path.open("r", encoding="utf-8-sig") as fh:
            snapshot = json.load(fh)
    except json.JSONDecodeError as exc:
        raise ContractValidationError(
            [
                f"[JSON] {path}: invalid JSON at line {exc.lineno} "
                f"column {exc.colno}: {exc.msg}"
            ],
            stage="parse",
        ) from exc
    except OSError as exc:
        raise ContractValidationError(
            [f"[JSON] {path}: cannot read file: {exc}"],
            stage="parse",
        ) from exc
    validate_snapshot(
        snapshot, retailer_key=retailer_key, verify_hash=verify_hash
    )
    return snapshot


# ---------------------------------------------------------------------------
# Schema validation
# ---------------------------------------------------------------------------


def _path_to_string(path: Iterable[Any]) -> str:
    result = "$"
    for part in path:
        if isinstance(part, int):
            result += f"[{part}]"
        else:
            result += f".{part}"
    return result


def _schema_errors(snapshot: Any) -> list[str]:
    errors = []
    for error in _VALIDATOR.iter_errors(snapshot):
        path = _path_to_string(error.absolute_path)
        errors.append(f"[SCHEMA] {path}: {error.message}")
    return errors


# ---------------------------------------------------------------------------
# Semantic validation
# ---------------------------------------------------------------------------


def _decimal(value: Any) -> Decimal | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = Decimal(value)
    except InvalidOperation:
        return None
    if not parsed.is_finite():
        return None
    return parsed


def _iter_timestamps(value: Any, path: str = "$") -> Iterator[tuple[str, str]]:
    if isinstance(value, dict):
        for key, item in value.items():
            child = f"{path}.{key}"
            if key in _DATETIME_KEYS and isinstance(item, str):
                yield child, item
            else:
                yield from _iter_timestamps(item, child)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _iter_timestamps(item, f"{path}[{index}]")


def _iter_urls(value: Any, path: str = "$") -> Iterator[tuple[str, str]]:
    if isinstance(value, dict):
        for key, item in value.items():
            child = f"{path}.{key}"
            if "source_record" in child:
                continue
            if isinstance(item, str) and (
                key == "url" or key.endswith("_url")
            ):
                yield child, item
            else:
                yield from _iter_urls(item, child)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _iter_urls(item, f"{path}[{index}]")


def _iter_evidence_refs(
    value: Any, path: str = "$", *, key_name: str = "evidence_refs"
) -> Iterator[tuple[str, str]]:
    if isinstance(value, dict):
        for key, item in value.items():
            child = f"{path}.{key}"
            if key == key_name and isinstance(item, list):
                for index, ref in enumerate(item):
                    if isinstance(ref, str):
                        yield f"{child}[{index}]", ref
            else:
                yield from _iter_evidence_refs(item, child, key_name=key_name)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _iter_evidence_refs(
                item, f"{path}[{index}]", key_name=key_name
            )


def _iter_field_values(
    value: Any, path: str = "$"
) -> Iterator[tuple[str, str, Any]]:
    """Yield ``(state, path, value)`` for stateful field wrappers."""

    if isinstance(value, dict):
        state = value.get("state")
        if isinstance(state, str) and "value" in value:
            yield state, f"{path}.value", value.get("value")
        if isinstance(state, str) and "values" in value:
            for index, item in enumerate(value.get("values") or []):
                yield state, f"{path}.values[{index}]", item
        for key, item in value.items():
            yield from _iter_field_values(item, f"{path}.{key}")
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _iter_field_values(item, f"{path}[{index}]")


def _iter_secret_keys(
    value: Any, path: str = "$"
) -> Iterator[tuple[str, str]]:
    if isinstance(value, dict):
        for key, item in value.items():
            child = f"{path}.{key}"
            if _SECRET_KEY_RE.search(str(key)):
                yield child, "secret-like key is forbidden"
            if isinstance(item, str) and _SECRET_VALUE_RE.search(item):
                yield child, "value looks like a credential/secret"
            yield from _iter_secret_keys(item, child)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _iter_secret_keys(item, f"{path}[{index}]")


def _validate_url_domain(url: str, allowed: list[str]) -> str | None:
    try:
        parts = urlsplit(url)
    except ValueError:
        return "URL cannot be parsed"
    if parts.scheme != "https":
        return "URL must use https"
    if parts.username or parts.password:
        return "URL must not contain credentials"
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        return "URL has no host"
    if not any(
        host == domain.lower() or host.endswith("." + domain.lower())
        for domain in allowed
    ):
        return (
            f"host '{host}' is not in the allowed domains for this retailer: "
            + ", ".join(allowed)
        )
    return None


def _parse_timestamp(value: str) -> datetime | None:
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed


def _semantic_errors(
    snapshot: dict[str, Any], *, verify_hash: bool
) -> list[str]:
    errors: list[str] = []

    def add(code: str, path: str, message: str) -> None:
        errors.append(f"[{code}] {path}: {message}")

    retailer_key = snapshot.get("retailer_key")
    canonical_keys = set(REGISTRY_META["canonical_retailer_keys"])
    if retailer_key not in canonical_keys:
        add(
            "RETAILER_KEY",
            "$.retailer_key",
            f"unknown retailer key {retailer_key!r}",
        )
        return errors

    if snapshot.get("contract") != CONTRACT_ID:
        add("CONTRACT_ID", "$.contract", f"expected {CONTRACT_ID!r}")
    version = snapshot.get("schema_version")
    if not isinstance(version, str) or not _SEMVER_RE.fullmatch(version):
        add(
            "SCHEMA_VERSION",
            "$.schema_version",
            "must be a SemVer string such as '1.0.0'",
        )
    else:
        major = version.split(".", 1)[0]
        if major not in SUPPORTED_SCHEMA_MAJORS:
            add(
                "SCHEMA_VERSION",
                "$.schema_version",
                f"unsupported MAJOR version {major!r}; "
                f"supported: {', '.join(SUPPORTED_SCHEMA_MAJORS)}",
            )
        elif version not in SUPPORTED_SCHEMA_VERSIONS:
            add(
                "SCHEMA_VERSION",
                "$.schema_version",
                f"unsupported schema version {version!r}; "
                f"supported: {', '.join(SUPPORTED_SCHEMA_VERSIONS)}",
            )

    identity = snapshot.get("identity") or {}
    source = snapshot.get("source") or {}
    payload = snapshot.get("retailer_payload") or {}
    store = snapshot.get("store_context") or {}
    product = snapshot.get("product")

    for path, obj in (
        ("$.identity.retailer_key", identity),
        ("$.source.retailer_key", source),
        ("$.retailer_payload.retailer_key", payload),
    ):
        if obj.get("retailer_key") != retailer_key:
            add(
                "RETAILER_KEY_MISMATCH",
                path,
                f"must equal $.retailer_key ({retailer_key!r})",
            )

    if snapshot.get("collector_version") != source.get("collector_version"):
        add(
            "COLLECTOR_VERSION_MISMATCH",
            "$.collector_version",
            "must equal $.source.collector_version",
        )

    # --- timestamps (schema also checks format; this is the timezone guard) --
    for path, value in _iter_timestamps(snapshot):
        if _parse_timestamp(value) is None:
            add(
                "TIMESTAMP_TIMEZONE",
                path,
                f"{value!r} must be a timezone-aware ISO-8601 timestamp",
            )

    # --- money and price observations --------------------------------------
    allowed_currencies = set(REGISTRY_META.get("allowed_currencies", []))
    store_currency = store.get("currency_context")
    observations = snapshot.get("price_observations") or []
    conditions = snapshot.get("condition_evidence") or []
    condition_by_id: dict[str, dict[str, Any]] = {}
    observation_by_id: dict[str, dict[str, Any]] = {}

    for index, cond in enumerate(conditions):
        path = f"$.condition_evidence[{index}]"
        cid = cond.get("condition_id")
        if cid in condition_by_id:
            add("CONDITION_ID_DUPLICATE", f"{path}.condition_id", "duplicate id")
        else:
            condition_by_id[cid] = cond
        if cond.get("association_status") == "linked":
            linked = cond.get("linked_observation_ids") or []
            if not linked:
                add(
                    "CONDITION_LINK_EMPTY",
                    f"{path}.linked_observation_ids",
                    "linked condition must reference at least one price",
                )
        normalized = cond.get("normalized")
        if isinstance(normalized, dict):
            percent = _decimal(normalized.get("discount_percent"))
            if percent is not None and percent > 100:
                add(
                    "CONDITION_DISCOUNT_RANGE",
                    f"{path}.normalized.discount_percent",
                    "discount_percent must be <= 100",
                )

    for index, obs in enumerate(observations):
        path = f"$.price_observations[{index}]"
        oid = obs.get("observation_id")
        if oid in observation_by_id:
            add("PRICE_ID_DUPLICATE", f"{path}.observation_id", "duplicate id")
        else:
            observation_by_id[oid] = obs

        value = _decimal(obs.get("value"))
        if value is None or value <= 0:
            add(
                "PRICE_VALUE",
                f"{path}.value",
                "price must be a positive decimal string",
            )
        elif value > Decimal("1000000000000"):
            add("PRICE_RANGE", f"{path}.value", "price is unreasonably large")

        if obs.get("currency") not in allowed_currencies:
            add(
                "PRICE_CURRENCY",
                f"{path}.currency",
                f"currency must be one of {sorted(allowed_currencies)}",
            )
        if store_currency and obs.get("currency") != store_currency:
            add(
                "PRICE_CURRENCY_CONTEXT",
                f"{path}.currency",
                "must equal $.store_context.currency_context",
            )

        validity = obs.get("validity")
        if isinstance(validity, dict):
            start = _parse_timestamp(str(validity.get("from", "")))
            end_value = validity.get("to")
            end = (
                _parse_timestamp(str(end_value))
                if isinstance(end_value, str)
                else None
            )
            if start is not None and end is not None and end < start:
                add(
                    "VALIDITY_INTERVAL",
                    f"{path}.validity",
                    "validity.to must not be earlier than validity.from",
                )

        role = obs.get("price_role")
        if role in _PRICE_ROLES_WITH_UNIT and not obs.get("unit"):
            add(
                "PRICE_UNIT_REQUIRED",
                f"{path}.unit",
                f"price_role {role!r} requires a unit",
            )
        if role == "bundle" and not obs.get("bundle_quantity"):
            add(
                "PRICE_BUNDLE_QUANTITY",
                f"{path}.bundle_quantity",
                "bundle price requires bundle_quantity",
            )

        association = obs.get("association_status")
        condition_ref = obs.get("condition_ref")
        if association == "linked":
            if not condition_ref:
                add(
                    "PRICE_CONDITION_MISSING",
                    f"{path}.condition_ref",
                    "linked price must reference a condition",
                )
            else:
                cond = condition_by_id.get(condition_ref)
                if cond is None:
                    add(
                        "PRICE_CONDITION_UNKNOWN",
                        f"{path}.condition_ref",
                        f"condition {condition_ref!r} does not exist",
                    )
                else:
                    if cond.get("association_status") != "linked":
                        add(
                            "PRICE_CONDITION_AMBIGUOUS",
                            f"{path}.condition_ref",
                            "condition is not confirmed as linked by the source",
                        )
                    linked = cond.get("linked_observation_ids") or []
                    if oid not in linked:
                        add(
                            "PRICE_CONDITION_BACKLINK",
                            f"{path}.condition_ref",
                            "condition does not list this observation as linked",
                        )
        elif condition_ref is not None:
            add(
                "PRICE_CONDITION_FORBIDDEN",
                f"{path}.condition_ref",
                "condition_ref is only allowed for association_status='linked'",
            )

    for index, cond in enumerate(conditions):
        path = f"$.condition_evidence[{index}]"
        if cond.get("association_status") != "linked":
            if cond.get("linked_observation_ids"):
                add(
                    "CONDITION_LINK_FORBIDDEN",
                    f"{path}.linked_observation_ids",
                    "unlinked/ambiguous condition must not list observations",
                )
            continue
        for oid in cond.get("linked_observation_ids") or []:
            obs = observation_by_id.get(oid)
            if obs is None:
                add(
                    "CONDITION_OBSERVATION_UNKNOWN",
                    f"{path}.linked_observation_ids",
                    f"observation {oid!r} does not exist",
                )
                continue
            if (
                obs.get("association_status") != "linked"
                or obs.get("condition_ref") != cond.get("condition_id")
            ):
                add(
                    "CONDITION_OBSERVATION_BACKLINK",
                    f"{path}.linked_observation_ids",
                    "observation does not point back to this condition",
                )

    # --- price range as collected (ADR-1) -----------------------------------
    range_block = payload.get("price_range_as_collected")
    if isinstance(range_block, dict):
        low = _decimal(range_block.get("min"))
        high = _decimal(range_block.get("max"))
        if low is not None and high is not None and low > high:
            add(
                "PRICE_RANGE_ORDER",
                "$.retailer_payload.price_range_as_collected",
                "min must be <= max; the range is not rewritten or averaged",
            )

    # --- identity -----------------------------------------------------------
    external_id = identity.get("external_product_id")
    id_type = identity.get("id_value_type")
    status = identity.get("identity_status")
    if external_id is None:
        if id_type is not None:
            add(
                "IDENTITY_TYPE",
                "$.identity.id_value_type",
                "must be null when external_product_id is null",
            )
        if status != "unresolved":
            add(
                "IDENTITY_STATUS",
                "$.identity.identity_status",
                "missing external_product_id requires 'unresolved'",
            )
    else:
        actual_type = (
            "integer"
            if isinstance(external_id, int) and not isinstance(external_id, bool)
            else "string"
            if isinstance(external_id, str)
            else "invalid"
        )
        if actual_type == "invalid":
            add(
                "IDENTITY_TYPE",
                "$.identity.external_product_id",
                "must be a string, integer, or null",
            )
        elif id_type != actual_type:
            add(
                "IDENTITY_TYPE_MISMATCH",
                "$.identity.id_value_type",
                f"must be {actual_type!r} to preserve the source ID type",
            )
        if isinstance(external_id, str) and not external_id.strip():
            add(
                "IDENTITY_EMPTY",
                "$.identity.external_product_id",
                "identifier must not be blank",
            )
        if status == "unresolved":
            add(
                "IDENTITY_STATUS",
                "$.identity.identity_status",
                "unresolved conflicts with a present external ID",
            )
        if not identity.get("identity_evidence"):
            add(
                "IDENTITY_EVIDENCE",
                "$.identity.identity_evidence",
                "present external ID requires evidence",
            )

    identity_evidence = identity.get("identity_evidence") or []
    if status == "recovered_from_url":
        url_evidence = [
            ev
            for ev in identity_evidence
            if isinstance(ev, dict)
            and isinstance(ev.get("locator"), dict)
            and ev["locator"].get("kind") == "url_path"
        ]
        if not url_evidence:
            add(
                "IDENTITY_URL_EVIDENCE",
                "$.identity.identity_evidence",
                "recovered_from_url requires a url_path locator",
            )
        else:
            observed = url_evidence[0].get("observed_value")
            if (
                observed is not None
                and external_id is not None
                and str(observed) != str(external_id)
            ):
                add(
                    "IDENTITY_RECOVERY_MISMATCH",
                    "$.identity.identity_evidence",
                    "url_path evidence value must equal the recovered external ID",
                )

        for index, extra in enumerate(identity.get("additional_ids") or []):
            if (
                extra.get("kind") in ("sku", "plu")
                and external_id is not None
                and str(extra.get("value")) != str(external_id)
            ):
                add(
                    "IDENTITY_CONFLICT",
                    f"$.identity.additional_ids[{index}]",
                    "recovered ID conflicts with a declared identifier",
                )

        source_record = payload.get("source_record")
        if isinstance(source_record, dict) and source_record.get("product_id") not in (
            None,
            "",
        ):
            add(
                "IDENTITY_RECOVERED_AS_DECLARED",
                "$.retailer_payload.source_record.product_id",
                "a recovered ID must not be presented as a declared product_id",
            )
    elif status == "conflicted":
        candidates: set[str] = set()
        if external_id is not None:
            candidates.add(str(external_id))
        for extra in identity.get("additional_ids") or []:
            if extra.get("kind") in (
                "sku",
                "plu",
                "ean",
                "gtin",
                "upc",
                "internal_id",
                "other",
            ):
                candidates.add(str(extra.get("value")))
        if len(candidates) < 2:
            add(
                "IDENTITY_CONFLICT",
                "$.identity.identity_status",
                "conflicted requires at least two distinct candidate identifiers",
            )

    seen_additional: set[tuple[str, str, str]] = set()
    for index, extra in enumerate(identity.get("additional_ids") or []):
        path = f"$.identity.additional_ids[{index}]"
        value = extra.get("value")
        value_type = extra.get("value_type")
        actual = (
            "integer"
            if isinstance(value, int) and not isinstance(value, bool)
            else "string"
            if isinstance(value, str)
            else "invalid"
        )
        if actual == "invalid" or value_type != actual:
            add(
                "ADDITIONAL_ID_TYPE",
                f"{path}.value_type",
                "value_type must match the exact source value type",
            )
        key = (str(extra.get("kind")), str(value), str(value_type))
        if key in seen_additional:
            add("ADDITIONAL_ID_DUPLICATE", path, "duplicate additional ID")
        seen_additional.add(key)

    gtin = identity.get("gtin")
    if isinstance(gtin, dict):
        value = gtin.get("value")
        if not is_valid_gtin(value):
            add(
                "GTIN_CHECKSUM",
                "$.identity.gtin.value",
                "GTIN/EAN value has an invalid length or check digit",
            )
        fmt = gtin.get("format")
        expected_length = GTIN_FORMAT_LENGTHS.get(fmt)
        if expected_length is not None and isinstance(value, str) and len(value) != expected_length:
            add(
                "GTIN_FORMAT",
                "$.identity.gtin.format",
                f"{fmt} does not match a {len(value)}-digit value",
            )

    # --- URLs and domains ----------------------------------------------------
    allowed_domains = REGISTRY_META.get("source_domains", {}).get(
        retailer_key, []
    )
    for path, url in _iter_urls(snapshot):
        problem = _validate_url_domain(url, allowed_domains)
        if problem:
            add("URL_DOMAIN", path, problem)

    # --- source/catalog record hash -----------------------------------------
    catalog_reference = source.get("catalog_reference")
    if isinstance(catalog_reference, dict):
        record_hash = catalog_reference.get("record_hash")
        source_record = payload.get("source_record")
        if record_hash and source_record is not None:
            actual = compute_catalog_record_hash(source_record)
            if actual != record_hash:
                add(
                    "CATALOG_RECORD_HASH",
                    "$.source.catalog_reference.record_hash",
                    "does not match canonical hash of retailer_payload.source_record",
                )

    # --- assets --------------------------------------------------------------
    assets = snapshot.get("assets") or {}
    images = assets.get("images") or []
    documents = assets.get("documents") or []
    image_ids: set[str] = set()
    positions: set[int] = set()
    image_urls: set[str] = set()
    primary_images: list[dict[str, Any]] = []
    last_position = 0
    for index, image in enumerate(images):
        path = f"$.assets.images[{index}]"
        asset_id = image.get("asset_id")
        if asset_id in image_ids:
            add("ASSET_ID_DUPLICATE", f"{path}.asset_id", "duplicate asset_id")
        image_ids.add(asset_id)
        position = image.get("position")
        if position in positions:
            add("ASSET_POSITION_DUPLICATE", f"{path}.position", "duplicate position")
        positions.add(position)
        if isinstance(position, int) and position < last_position:
            add(
                "ASSET_POSITION_ORDER",
                f"{path}.position",
                "images must be ordered by ascending position",
            )
        if isinstance(position, int):
            last_position = position
        url = image.get("url")
        if url in image_urls:
            add("ASSET_URL_DUPLICATE", f"{path}.url", "duplicate image URL")
        image_urls.add(url)
        if image.get("role") == "primary":
            primary_images.append(image)

    if assets.get("state") == "present":
        if not images:
            add("ASSETS_EMPTY", "$.assets.images", "present assets require images")
        if len(primary_images) != 1:
            add(
                "ASSET_PRIMARY_COUNT",
                "$.assets.images",
                "exactly one image must have role='primary'",
            )
        else:
            primary = primary_images[0]
            if primary.get("position") != 1:
                add(
                    "ASSET_PRIMARY_POSITION",
                    "$.assets.images",
                    "primary image must have position 1",
                )
            if assets.get("primary_asset_id") != primary.get("asset_id"):
                add(
                    "ASSET_PRIMARY_REF",
                    "$.assets.primary_asset_id",
                    "must reference the image with role='primary'",
                )
    else:
        if images:
            add(
                "ASSETS_STATE",
                "$.assets.images",
                "non-present assets must not contain images",
            )
        if assets.get("primary_asset_id") is not None:
            add(
                "ASSETS_STATE",
                "$.assets.primary_asset_id",
                "non-present assets must not set primary_asset_id",
            )

    seen_asset_ids = set(image_ids)
    for index, document in enumerate(documents):
        path = f"$.assets.documents[{index}]"
        asset_id = document.get("asset_id")
        if asset_id in seen_asset_ids:
            add("ASSET_ID_DUPLICATE", f"{path}.asset_id", "duplicate asset_id")
        seen_asset_ids.add(asset_id)

    # --- product field states ------------------------------------------------
    if product is None:
        if snapshot.get("collection_status") in ("success", "partial"):
            add(
                "PRODUCT_REQUIRED",
                "$.product",
                "success/partial snapshots require a product object",
            )
    else:
        name = product.get("name")
        if not isinstance(name, str) or not name.strip():
            add("PRODUCT_NAME", "$.product.name", "must be a non-empty string")
        for state, path, value in _iter_field_values(product):
            if state == "present" and isinstance(value, str) and not value.strip():
                add("FIELD_EMPTY", path, "present field must not be blank")

        reviews = product.get("reviews") or {}
        rating = _decimal(reviews.get("rating"))
        scale = reviews.get("rating_scale")
        if rating is not None:
            if rating < 0:
                add("REVIEW_RATING", "$.product.reviews.rating", "must be >= 0")
            if isinstance(scale, int) and rating > Decimal(scale):
                add(
                    "REVIEW_RATING",
                    "$.product.reviews.rating",
                    f"must be <= rating_scale ({scale})",
                )

    # --- evidence references and integrity -----------------------------------
    evidence_items = snapshot.get("evidence") or []
    evidence_ids: set[str] = set()
    for index, item in enumerate(evidence_items):
        path = f"$.evidence[{index}]"
        eid = item.get("evidence_id")
        if eid in evidence_ids:
            add("EVIDENCE_ID_DUPLICATE", f"{path}.evidence_id", "duplicate id")
        evidence_ids.add(eid)
        raw_value = item.get("raw_value")
        content_hash = item.get("content_hash")
        if isinstance(raw_value, str) and content_hash:
            if _hash_text(raw_value) != content_hash:
                add(
                    "EVIDENCE_HASH",
                    f"{path}.content_hash",
                    "does not match SHA-256 of raw_value",
                )

    for path, ref in _iter_evidence_refs(snapshot):
        if ref not in evidence_ids:
            add("EVIDENCE_REF_UNKNOWN", path, f"evidence {ref!r} is not defined")

    raw_evidence = snapshot.get("raw_evidence") or []
    raw_ids: set[str] = set()
    for index, item in enumerate(raw_evidence):
        path = f"$.raw_evidence[{index}]"
        rid = item.get("evidence_id")
        if rid in raw_ids:
            add("RAW_EVIDENCE_ID_DUPLICATE", f"{path}.evidence_id", "duplicate id")
        raw_ids.add(rid)
        content = item.get("content")
        if isinstance(content, str):
            if item.get("sha256") != _hash_text(content):
                add(
                    "RAW_EVIDENCE_HASH",
                    f"{path}.sha256",
                    "does not match SHA-256 of stored content",
                )
            byte_length = len(content.encode("utf-8"))
            if item.get("byte_length") != byte_length:
                add(
                    "RAW_EVIDENCE_LENGTH",
                    f"{path}.byte_length",
                    f"must equal stored UTF-8 byte length ({byte_length})",
                )

    for path, ref in _iter_evidence_refs(
        snapshot, key_name="raw_evidence_refs"
    ):
        if ref not in raw_ids:
            add(
                "RAW_EVIDENCE_REF_UNKNOWN",
                path,
                f"raw evidence {ref!r} is not defined",
            )

    # --- collection status and diagnostics -----------------------------------
    diagnostics = snapshot.get("diagnostics") or []
    severities = [d.get("severity") for d in diagnostics]
    status = snapshot.get("collection_status")
    if status == "success":
        if any(sev in ("warning", "error") for sev in severities):
            add(
                "STATUS_NOT_SUCCESS",
                "$.collection_status",
                "success cannot contain warning/error diagnostics",
            )
        if identity.get("identity_status") not in ("verified", "declared"):
            add(
                "STATUS_IDENTITY",
                "$.collection_status",
                "success requires identity_status 'verified' or 'declared'",
            )
        if external_id is None:
            add(
                "STATUS_IDENTITY",
                "$.collection_status",
                "success requires an external_product_id",
            )
    elif status == "partial":
        if not any(sev in ("warning", "error") for sev in severities):
            add(
                "STATUS_PARTIAL",
                "$.collection_status",
                "partial requires at least one warning/error diagnostic",
            )
        if external_id is None:
            add(
                "STATUS_PARTIAL",
                "$.collection_status",
                "partial requires an external_product_id",
            )
        if identity.get("identity_status") in ("unresolved", "conflicted"):
            add(
                "STATUS_PARTIAL",
                "$.collection_status",
                "partial requires resolved identity",
            )
    else:
        if not any(sev in ("warning", "error") for sev in severities):
            add(
                "STATUS_DIAGNOSTIC",
                "$.collection_status",
                f"status {status!r} requires a warning/error diagnostic",
            )
        if status == "identity_unresolved":
            if identity.get("identity_status") != "unresolved":
                add(
                    "STATUS_IDENTITY",
                    "$.collection_status",
                    "identity_unresolved requires identity_status='unresolved'",
                )
            if external_id is not None:
                add(
                    "STATUS_IDENTITY",
                    "$.collection_status",
                    "identity_unresolved requires a null external_product_id",
                )

    # --- secrets -------------------------------------------------------------
    for path, message in _iter_secret_keys(snapshot):
        add("SECRET_FORBIDDEN", path, message)

    # --- snapshot hash -------------------------------------------------------
    if verify_hash:
        expected = compute_snapshot_hash(snapshot)
        actual = (snapshot.get("integrity") or {}).get("snapshot_hash")
        if actual != expected:
            add(
                "SNAPSHOT_HASH",
                "$.integrity.snapshot_hash",
                f"expected {expected}, got {actual}",
            )

    return errors


def validate_snapshot(
    snapshot: Any,
    *,
    retailer_key: str | None = None,
    verify_hash: bool = True,
) -> dict[str, Any]:
    """Validate a snapshot and return it unchanged.

    Raises :class:`ContractValidationError` on the first failing stage. Schema
    failures and semantic failures are reported together within their stage.
    """

    if not isinstance(snapshot, dict):
        raise ContractValidationError(
            ["[SCHEMA] $: snapshot must be a JSON object"],
            stage="schema",
        )

    if retailer_key is not None:
        resolved = resolve_retailer_key(retailer_key)
        if snapshot.get("retailer_key") != resolved:
            raise ContractValidationError(
                [
                    f"[SEMANTIC] $.retailer_key: expected {resolved!r}, "
                    f"got {snapshot.get('retailer_key')!r}"
                ],
                stage="semantic",
            )

    schema_errors = _schema_errors(snapshot)
    if schema_errors:
        raise ContractValidationError(schema_errors, stage="schema")

    semantic_errors = _semantic_errors(snapshot, verify_hash=verify_hash)
    if semantic_errors:
        raise ContractValidationError(semantic_errors, stage="semantic")

    return snapshot


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _cli(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Validate Grocery product-details JSON snapshot(s)."
    )
    parser.add_argument("paths", nargs="+", help="JSON file(s) or directories")
    parser.add_argument(
        "--retailer",
        default=None,
        help="expected canonical retailer key",
    )
    parser.add_argument(
        "--no-hash",
        action="store_true",
        help="do not verify integrity.snapshot_hash",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="only print failures",
    )
    args = parser.parse_args(argv)

    files: list[Path] = []
    for raw in args.paths:
        path = Path(raw)
        if path.is_dir():
            files.extend(sorted(path.rglob("*.json")))
        else:
            files.append(path)

    failed = 0
    for path in files:
        try:
            load_and_validate(
                path,
                retailer_key=args.retailer,
                verify_hash=not args.no_hash,
            )
        except ContractValidationError as exc:
            failed += 1
            print(f"FAIL {path}")
            for message in exc.messages:
                print(f"  {message}")
        else:
            if not args.quiet:
                print(f"OK   {path}")

    if failed:
        print(f"\n{failed} of {len(files)} file(s) failed validation")
        return 1
    print(f"\n{len(files)} file(s) passed validation")
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
