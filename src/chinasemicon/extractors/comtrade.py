"""UN Comtrade public API: no key, one period per request, 500 records at most."""

import json
from datetime import date

from .. import http
from ..pipeline import add_document, add_observations, start_run
from ..store import Store

BASE = "https://comtradeapi.un.org/public/v1"
RECORD_CAP = 500
EDITIONS = {"H4": "HS2012", "H5": "HS2017", "H6": "HS2022"}
FLOWS = {"M": "trade_import_value", "X": "trade_export_value"}


def parse(payload: dict, code: str) -> list[dict]:
    """Turn a Comtrade response into records, refusing truncated or unexpected data."""
    if payload.get("error"):
        raise ValueError(f"Comtrade error: {payload['error']}")
    rows = payload["data"]
    if len(rows) >= RECORD_CAP:
        raise ValueError(f"response reached the {RECORD_CAP}-record cap and may be incomplete")
    records = []
    for row in rows:
        if row["cmdCode"] != code:
            raise ValueError(f"asked for {code}, received {row['cmdCode']}")
        # Keep totals only: other rows break the same trade down by transport mode,
        # customs procedure or second partner, and would double count it.
        if (row["motCode"], row["customsCode"], row["partner2Code"]) != (0, "C00", 0):
            continue
        edition = EDITIONS.get(row["classificationCode"])
        if edition is None:
            raise ValueError(f"unsupported classification {row['classificationCode']}")
        partner = "WLD" if row["partnerCode"] == 0 else row["partnerISO"]
        valuation = "CIF" if row["flowCode"] == "M" else "FOB"
        records.append({
            "variable_id": FLOWS[row["flowCode"]], "entity_id": row["reporterISO"],
            "counterparty_id": partner, "hs_edition": edition, "product_code": code,
            "period": str(row["period"]), "basis": "reported",
            "value_original": json.dumps(row["primaryValue"]), "unit_original": "USD",
            "locator": f"data[reporter={row['reporterCode']},partner={row['partnerCode']},"
                       f"flow={row['flowCode']}].primaryValue",
            "extraction_method": "api",
            "notes": f"{valuation}; isReported={row['isReported']}; isAggregate={row['isAggregate']}"})
    return records


def release_date(reporter: int, year: int) -> date | None:
    response = http.get(f"{BASE}/getDA/C/A/HS", {"reporterCode": reporter, "period": year}, api=True)
    dates = [row["lastReleased"][:10] for row in response.json()["data"] if row.get("lastReleased")]
    return date.fromisoformat(max(dates)) if dates else None


def collect(store: Store, operator: str, *, code: str, year: int, flow: str,
            reporter: int = 156, partner: int | None = 0,
            revise_reason: str | None = None) -> dict[str, int]:
    """Collect annual trade in one HS code. ``partner=None`` means every partner."""
    params = {"reporterCode": reporter, "period": year, "flowCode": flow, "cmdCode": code,
              "motCode": 0, "customsCode": "C00", "partner2Code": 0, "includeDesc": "true"}
    if partner is not None:
        params["partnerCode"] = partner
    response = http.get(f"{BASE}/preview/C/A/HS", params, api=True)
    records = parse(response.json(), code)
    if not records:
        raise ValueError(f"Comtrade has no data for {params}")
    run_id = start_run(store, "comtrade", operator, **params)
    document_id = add_document(
        store, run_id, source_id="un_comtrade", url=str(response.url),
        title=f"UN Comtrade annual HS {code}, reporter {reporter}, {flow}, {year}",
        content=response.content, media_type="application/json",
        publication_date=release_date(reporter, year))
    return add_observations(store, run_id, document_id, records, revise_reason)
