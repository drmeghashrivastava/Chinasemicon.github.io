"""World Bank Indicators API (no key)."""

import json
from datetime import date
from decimal import Decimal

from .. import http
from ..pipeline import add_document, add_observations, start_run
from ..store import Store

INDICATORS = {"NY.GDP.MKTP.CD": ("gdp_current_usd", "USD"),
              "PA.NUS.FCRF": ("exchange_rate_usd", "LCU per USD")}


def _digits(value: Decimal) -> str:
    return f"{round(value, 9) if -value.as_tuple().exponent > 9 else value:f}"


def _locator(indicator: str, row: dict) -> str:
    # A locator identifies one API cell, so another economy must have its own.
    place = "" if row["countryiso3code"] == "CHN" else f"{row['countryiso3code']},"
    return f"{indicator}[{place}{row['date']}].value"


def parse(text: str, indicator: str) -> tuple[date, list[dict]]:
    variable_id, unit = INDICATORS[indicator]
    # Decimal keeps the published digits, which float parsing would round. The database
    # holds nine decimals, so a longer rate is rounded there.
    payload = json.loads(text, parse_float=Decimal, parse_int=Decimal)
    if len(payload) != 2 or payload[1] is None:
        raise ValueError(f"unexpected World Bank response: {text[:200]}")
    meta, rows = payload
    if meta["pages"] != 1:
        raise ValueError("response spans several pages; request fewer years")
    records = [{
        "variable_id": variable_id, "entity_id": row["countryiso3code"], "period": row["date"],
        "basis": "reported", "value_original": _digits(row["value"]), "unit_original": unit,
        "locator": _locator(indicator, row), "extraction_method": "api"}
        for row in rows if row["value"] is not None]
    return date.fromisoformat(meta["lastupdated"]), records


def collect(store: Store, operator: str, *, indicator: str, start: int, end: int,
            country: str = "CHN", revise_reason: str | None = None) -> dict[str, int]:
    response = http.get(
        f"https://api.worldbank.org/v2/country/{country}/indicator/{indicator}",
        {"format": "json", "date": f"{start}:{end}", "per_page": 500}, api=True)
    updated, records = parse(response.text, indicator)
    run_id = start_run(store, "worldbank", operator, indicator=indicator, country=country,
                       start=start, end=end)
    document_id = add_document(
        store, run_id, source_id="world_bank", url=str(response.url),
        title=f"World Bank {indicator}, {country}, {start}-{end}", content=response.content,
        media_type="application/json", publication_date=updated)
    return add_observations(store, run_id, document_id, records, revise_reason)
