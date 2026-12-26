import argparse

import pytest

from rate import positive_float


def test_positive_float_accepts_positive_number():
    assert positive_float("5.5") == 5.5


@pytest.mark.parametrize("text", ["0", "-1", "-0.5", "nan", "inf", "abc"])
def test_positive_float_rejects_bad_input(text):
    with pytest.raises(argparse.ArgumentTypeError):
        positive_float(text)
