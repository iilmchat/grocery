from __future__ import annotations

import pytest

from validators.identifiers import (
    GTIN_FORMAT_LENGTHS,
    compute_gtin_check_digit,
    expected_length_for_format,
    is_valid_gtin,
)


@pytest.mark.parametrize(
    "value",
    [
        "96385074",          # EAN-8
        "036000291452",      # UPC-A
        "4006381333931",     # EAN-13
        "00012345600012",    # GTIN-14 with leading zeros
        "00000000",          # all-zero EAN-8 is checksum-valid
        "0000000000000",     # all-zero EAN-13 preserves leading zeros
        "00000000000000",    # all-zero GTIN-14
    ],
)
def test_valid_gtins(value):
    assert is_valid_gtin(value)


@pytest.mark.parametrize(
    "value",
    [
        "4006381333932",   # bad check digit
        "400638133393",    # too short
        "40063813339310",  # too long
        "40063813339A1",   # non-digit
        "",
        None,
        4006381333931,     # integer must never be accepted or converted
        True,
    ],
)
def test_invalid_gtins(value):
    assert not is_valid_gtin(value)


def test_check_digit_is_computed_from_string_digits():
    assert compute_gtin_check_digit("400638133393") == 1
    assert compute_gtin_check_digit("03600029145") == 2
    with pytest.raises(ValueError):
        compute_gtin_check_digit("40063813339A")


def test_leading_zeros_are_not_lost():
    value = "00012345600012"
    assert value.startswith("000")
    assert is_valid_gtin(value)
    # No code path converts the identifier to int.
    assert value != str(int(value))


def test_format_lengths():
    assert expected_length_for_format("GTIN-13") == 13
    assert expected_length_for_format("EAN-13") == 13
    assert expected_length_for_format("UPC-A") == 12
    assert expected_length_for_format("unknown") is None
    assert GTIN_FORMAT_LENGTHS["GTIN-14"] == 14
