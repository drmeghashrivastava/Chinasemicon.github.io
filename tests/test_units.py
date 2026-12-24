from decimal import Decimal

import pytest

from chinasemicon.units import convert, parse_number, parse_unit


@pytest.mark.parametrize("text, expected", [
    ("22,079,458,085.86", "22079458085.86"), ("１，２３４．５", "1234.5"),
    ("(1,234)", "-1234"), ("（56.7）", "-56.7"), ("−3.2", "-3.2"), ("0", "0")])
def test_parse_number(text, expected):
    assert parse_number(text) == Decimal(expected)


@pytest.mark.parametrize("text", ["", "-", "—", "不适用", "12-15", "1,23", "约100", "1.2.3", "(-5)"])
def test_parse_number_rejects_what_is_not_one_number(text):
    with pytest.raises(ValueError):
        parse_number(text)


@pytest.mark.parametrize("text, expected", [
    ("亿块", ("units", 10**8)), ("万亿元", ("CNY", 10**12)), ("百万美元", ("USD", 10**6)),
    ("千克", ("kg", 1)), ("万吨", ("kg", 10**7)), ("万片/月", ("wafers_per_month", 10**4)),
    ("US$ billion", None), ("％", ("percent", 1)),
    ("百万円", ("JPY", 10**6)), ("€ million", None), ("million EUR", ("EUR", 10**6)), ("人民币 亿元", None),
    ("CNY Million", ("CNY", 10**6))])
def test_parse_unit(text, expected):
    if expected is None:
        with pytest.raises(ValueError):
            parse_unit(text)
    else:
        assert parse_unit(text) == expected


def test_convert_never_changes_currency():
    assert convert("3,514", "亿块", "units") == 351_400_000_000
    with pytest.raises(ValueError, match="requires CNY"):
        convert("5", "亿美元", "CNY")
