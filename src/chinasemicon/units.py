"""Parse Chinese and English numbers and convert units.

Conversions are always computed here from the literal source text, never typed in
by a person or an agent. Currencies are never converted into one another.
"""

import re
import unicodedata
from decimal import Decimal

MULTIPLIERS = {
    "万亿": 10**12, "亿": 10**8, "千万": 10**7, "百万": 10**6, "万": 10**4, "千": 10**3,
    "trillion": 10**12, "billion": 10**9, "million": 10**6, "thousand": 10**3,
}
# Longest first, so 万亿元 is not read as 万 + 亿元 and 百万 is not read as 百.
_PREFIXES = sorted(MULTIPLIERS, key=len, reverse=True)

BASE_UNITS: dict[str, tuple[str, int]] = {}
for _unit, _factor, _names in [
    ("CNY", 1, "元 人民币元 人民币 cny rmb yuan"),
    ("USD", 1, "美元 usd us$ dollars"),
    ("HKD", 1, "港元 港币 hkd hk$"),
    ("EUR", 1, "欧元 eur €"),
    ("JPY", 1, "日元 日圆 円 jpy yen"),
    ("units", 1, "块 只 个 颗 台 套 件 units pieces"),
    ("chambers", 1, "腔 chambers"),
    ("wafers", 1, "片 wafers"),
    ("wafers_per_month", 1, "片/月 wafers/month wafers_per_month wpm"),
    ("kg", 1, "千克 公斤 kg"),
    ("kg", 1000, "吨 tonnes tonne t"),
    ("kWh", 1, "度 千瓦时 kwh"),
    ("percent", 1, "% percent"),
    ("lcu_per_usd", 1, "lcuperusd"),
    ("persons", 1, "人 名 persons"),
]:
    for _name in _names.split():
        BASE_UNITS[_name] = (_unit, _factor)


def normalise(text: str) -> str:
    """Convert full-width characters to ASCII and trim whitespace."""
    return unicodedata.normalize("NFKC", text).strip()


def parse_number(text: str) -> Decimal:
    """Parse a printed number such as ``１，２３４.５`` or ``(1,234)``.

    Raises ValueError for anything that is not exactly one number, including
    blanks and dashes: a missing value must not become zero.
    """
    s = normalise(text).replace("\u2212", "-").replace(" ", "")
    negative = s.startswith("(") and s.endswith(")")
    if negative:
        s = s[1:-1]
    if not re.fullmatch(r"[+-]?(\d+|\d{1,3}(,\d{3})+)(\.\d+)?", s):
        raise ValueError(f"not a single number: {text!r}")
    value = Decimal(s.replace(",", ""))
    if negative:
        if value < 0:
            raise ValueError(f"ambiguous sign: {text!r}")
        value = -value
    return value


def parse_unit(text: str) -> tuple[str, int]:
    """Return the canonical unit and multiplier, e.g. ``亿块`` -> (units, 10**8)."""
    s = re.sub(r"\s+", "", normalise(text).lower())
    if s in BASE_UNITS:
        return BASE_UNITS[s]
    for prefix in _PREFIXES:
        if s.startswith(prefix) and s[len(prefix):] in BASE_UNITS:
            unit, factor = BASE_UNITS[s[len(prefix):]]
            return unit, factor * MULTIPLIERS[prefix]
    code_first = re.fullmatch(r"(cny|usd|hkd|eur|jpy)(trillion|billion|million|thousand)", s)
    if code_first:  # "CNY million", as in English annual reports
        return code_first[1].upper(), MULTIPLIERS[code_first[2]]
    raise ValueError(f"unknown unit: {text!r}; add it to units.py")


def convert(value_original: str, unit_original: str, target_unit: str) -> Decimal:
    """Convert a printed value to the unit required by the data dictionary."""
    unit, factor = parse_unit(unit_original)
    if unit != target_unit:
        raise ValueError(f"{unit_original!r} is {unit}, but the variable requires {target_unit}")
    return parse_number(value_original) * factor


def paid_by_year(text: str) -> dict[int, str]:
    """Split ``2018: 565.0; 2019: 317.0`` into years and printed figures."""
    return {int(year): value for year, value in re.findall(r"(20\d\d): ([\d,.]+)", text)}
