from __future__ import annotations

import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parent / "fixtures"
VALID_DIR = FIXTURES / "valid"
INVALID_DIR = FIXTURES / "invalid"


def load_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8-sig") as fh:
        return json.load(fh)


@pytest.fixture(scope="session")
def valid_fixture_paths() -> list[Path]:
    return sorted(VALID_DIR.glob("*.json"))


@pytest.fixture(scope="session")
def invalid_fixture_paths() -> list[Path]:
    return sorted(INVALID_DIR.glob("*.json"))
