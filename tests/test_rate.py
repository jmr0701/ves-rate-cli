import argparse
import locale
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

import rate


def test_positive_float_accepts_positive_number():
    assert rate.positive_float("5.5") == 5.5


@pytest.mark.parametrize("text", ["0", "-1", "-0.5", "nan", "inf", "abc"])
def test_positive_float_rejects_bad_input(text):
    with pytest.raises(argparse.ArgumentTypeError):
        rate.positive_float(text)


@pytest.mark.parametrize(
    ("arguments", "expected_ves", "expected_parallel", "expected_eur"),
    [
        (["rate.py", "5000"], False, False, False),
        (["rate.py", "5000", "--ves"], True, False, False),
        (["rate.py", "5000", "-p"], False, True, False),
        (["rate.py", "5000", "--eur"], False, False, True),
    ],
)
def test_parse_args_reads_amounts_and_booleans(
    monkeypatch,
    arguments,
    expected_ves,
    expected_parallel,
    expected_eur,
):
    monkeypatch.setattr("sys.argv", arguments)

    args = rate.parse_args()

    assert args.amounts == [5000.0]
    assert args.ves is expected_ves
    assert args.paralelo is expected_parallel
    assert args.eur is expected_eur


def test_parse_args_reads_default_amount(monkeypatch):
    arguments = ["rate.py"]

    monkeypatch.setattr("sys.argv", arguments)

    args = rate.parse_args()

    assert args.amounts == [1.0]


def test_fmt_formats_regular_number():
    previous_locale = locale.setlocale(locale.LC_NUMERIC)
    try:
        locale.setlocale(locale.LC_NUMERIC, "C")
        assert rate.fmt(123.45) == "123.45"
    finally:
        locale.setlocale(locale.LC_NUMERIC, previous_locale)


def test_fmt_formats_small_number():
    previous_locale = locale.setlocale(locale.LC_NUMERIC)
    try:
        locale.setlocale(locale.LC_NUMERIC, "C")
        assert rate.fmt(0.000048) == "0.00005"
    finally:
        locale.setlocale(locale.LC_NUMERIC, previous_locale)


def run_main_with_result(
    monkeypatch,
    result,
    *,
    paralelo=False,
    ves=False,
    eur=False,
    amounts=None,
):
    monkeypatch.setattr(rate.locale, "setlocale", lambda *args: "C")
    monkeypatch.setattr(
        rate,
        "parse_args",
        lambda: argparse.Namespace(
            amounts=amounts if amounts is not None else [1.0],
            paralelo=paralelo,
            ves=ves,
            eur=eur,
        ),
    )
    monkeypatch.setattr(rate, "fmt", lambda value: f"{value:.2f}")

    get_rate = Mock(return_value=result)
    monkeypatch.setattr(rate, "get_rate", get_rate)
    return get_rate


def test_main_prints_usd_to_ves_conversion(monkeypatch, capsys):
    result = {
        "rate": 900.5,
        "updated_at": datetime.now(timezone.utc),
        "source": "DolarApi",
        "is_fallback": False,
        "is_cached": False,
    }
    get_rate = run_main_with_result(monkeypatch, result, amounts=[2.0])

    rate.main()

    captured = capsys.readouterr()
    assert "Official BCV rate: 900.50 Bs per USD" in captured.out
    assert "2.00 USD = 1801.00 Bs" in captured.out
    assert captured.err == ""
    get_rate.assert_called_once_with(
        "usd", "bcv", rate.fetch_primary, rate.fetch_fallback
    )


def test_main_prints_ves_to_usd_conversion(monkeypatch, capsys):
    result = {
        "rate": 900.5,
        "updated_at": datetime.now(timezone.utc),
        "source": "DolarApi",
        "is_fallback": False,
        "is_cached": False,
    }
    run_main_with_result(monkeypatch, result, ves=True, amounts=[1801.0])

    rate.main()

    captured = capsys.readouterr()
    assert "1801.00 Bs = 2.00 USD" in captured.out


def test_main_prints_eur_to_ves_conversion(monkeypatch, capsys):
    result = {
        "rate": 962.40,
        "updated_at": datetime.now(timezone.utc),
        "source": "DolarApi",
        "is_fallback": False,
        "is_cached": False,
    }
    get_rate = run_main_with_result(
        monkeypatch,
        result,
        eur=True,
        amounts=[2.0],
    )

    rate.main()

    captured = capsys.readouterr()
    assert "Official BCV rate: 962.40 Bs per EUR" in captured.out
    assert "2.00 EUR = 1924.80 Bs" in captured.out
    get_rate.assert_called_once_with(
        "eur", "bcv", rate.fetch_primary, rate.fetch_fallback
    )


def test_main_prints_ves_to_eur_conversion(monkeypatch, capsys):
    result = {
        "rate": 962.40,
        "updated_at": datetime.now(timezone.utc),
        "source": "DolarApi",
        "is_fallback": False,
        "is_cached": False,
    }
    run_main_with_result(
        monkeypatch,
        result,
        eur=True,
        ves=True,
        amounts=[1924.80],
    )

    rate.main()

    captured = capsys.readouterr()
    assert "1924.80 Bs = 2.00 EUR" in captured.out


@pytest.mark.parametrize(
    ("is_cached", "expected_warning"),
    [
        (False, "using chitty-bcv-api fallback"),
        (True, "using cached chitty-bcv-api rate"),
    ],
)
def test_main_warns_when_using_bcv_fallback(
    monkeypatch, capsys, is_cached, expected_warning
):
    result = {
        "rate": 900.5,
        "updated_at": datetime.now(timezone.utc),
        "source": "chitty-bcv-api",
        "is_fallback": True,
        "is_cached": is_cached,
        "primary_error": "primary unavailable",
    }
    run_main_with_result(monkeypatch, result)

    rate.main()

    captured = capsys.readouterr()
    assert "DolarApi unavailable" in captured.err
    assert expected_warning in captured.err


def test_main_warns_parallel_fallback_may_differ(monkeypatch, capsys):
    result = {
        "rate": 1121.55,
        "updated_at": datetime.now(timezone.utc),
        "source": "chitty-bcv-api",
        "is_fallback": True,
        "is_cached": False,
        "primary_error": "primary unavailable",
    }
    run_main_with_result(monkeypatch, result, paralelo=True)

    rate.main()

    captured = capsys.readouterr()
    assert "may differ from DolarApi's" in captured.err


@pytest.mark.parametrize(
    ("is_cached", "expected_warning"),
    [
        (False, "using chitty-bcv-api fallback"),
        (True, "using cached chitty-bcv-api rate"),
    ],
)
def test_main_warns_when_using_eur_fallback(
    monkeypatch, capsys, is_cached, expected_warning
):
    result = {
        "rate": 962.40,
        "updated_at": datetime.now(timezone.utc),
        "source": "chitty-bcv-api",
        "is_fallback": True,
        "is_cached": is_cached,
        "primary_error": "primary unavailable",
    }
    get_rate = run_main_with_result(
        monkeypatch,
        result,
        eur=True,
    )

    rate.main()

    captured = capsys.readouterr()
    assert "DolarApi unavailable" in captured.err
    assert expected_warning in captured.err
    get_rate.assert_called_once_with(
        "eur", "bcv", rate.fetch_primary, rate.fetch_fallback
    )


def test_main_warns_when_rate_is_stale(monkeypatch, capsys):
    result = {
        "rate": 900.5,
        "updated_at": datetime.now(timezone.utc) - timedelta(days=8),
        "source": "DolarApi",
        "is_fallback": False,
        "is_cached": False,
    }
    run_main_with_result(monkeypatch, result)

    rate.main()

    captured = capsys.readouterr()
    assert "Current rate has not been updated in " in captured.out


def test_main_exits_with_error_when_rate_fetch_fails(monkeypatch, capsys):
    monkeypatch.setattr(rate.locale, "setlocale", lambda *args: "C")
    monkeypatch.setattr(
        rate,
        "parse_args",
        lambda: argparse.Namespace(
            amounts=[1.0],
            paralelo=False,
            ves=False,
            eur=False,
        ),
    )
    monkeypatch.setattr(
        rate,
        "get_rate",
        Mock(side_effect=rate.RateFetchError("both sources failed")),
    )

    with pytest.raises(SystemExit) as error:
        rate.main()

    captured = capsys.readouterr()
    assert error.value.code == 1
    assert "both sources failed" in captured.err

