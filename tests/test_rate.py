import argparse
from datetime import datetime, timezone

import pytest

from core import build_result, parse_utc_timestamp
from rate import positive_float


def test_parse_utc_timestamp_with_z_suffix():
    result = parse_utc_timestamp("2026-12-20T14:30:00Z")
    assert result == datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc)


def test_parse_utc_timestamp_assumes_utc_when_no_timezone():
    result = parse_utc_timestamp("2026-12-18T14:30:00")

    assert result.tzinfo is not None
    assert result == datetime(2026, 12, 18, 14, 30, tzinfo=timezone.utc)


@pytest.mark.parametrize("bad_rate", [0, -1, -0.5])
def test_build_result_rejects_non_positive_rate(bad_rate):
    with pytest.raises(ValueError):
        build_result(bad_rate, datetime.now(timezone.utc))


def test_build_result_accepts_positive_rate():
    rate = 886.23
    updated_at = datetime(2026, 12, 20, 14, 30, tzinfo=timezone.utc)

    result = build_result(rate, updated_at)

    assert result == {"rate": rate, "updated_at": updated_at}


def test_build_result_rejects_naive_datetime():
    naive_date = datetime(2026, 12, 18, 14, 30)

    with pytest.raises(ValueError):
        build_result(886.23, naive_date)


def test_positive_float_accepts_positive_number():
    assert positive_float("5.5") == 5.5


@pytest.mark.parametrize("text", ["0", "-1", "-0.5", "nan", "inf", "abc"])
def test_positive_float_rejects_bad_input(text):
    with pytest.raises(argparse.ArgumentTypeError):
        positive_float(text)
