"""UN Comtrade public API: no key, one year per request, 500 records at most."""

import json
from collections.abc import Iterator
from datetime import date
from pathlib import Path

from .. import http
from ..pipeline import add_document, add_observations, start_run
from ..store import open_store

BASE = "https://comtradeapi.un.org/public/v1"
RECORD_CAP = 500
CODES_PER_REQUEST = 6
EDITIONS = {"H4": "HS2012", "H5": "HS2017", "H6": "HS2022"}
FLOWS = {"M": "trade_import_value", "X": "trade_export_value"}
# Comtrade gives partners 473 (LAIA, nes) and 636 (Rest of America, nes) the same label, A79.
SHARED_LABELS = {636: "A79_636"}


class Truncated(ValueError):
    """The response reached the record cap, so it may be incomplete."""


def parse(payload: dict, codes: set[str]) -> list[dict]:
    """Turn a Comtrade response into records, refusing truncated or unexpected data."""
    if payload.get("error"):
        raise ValueError(f"Comtrade error: {payload['error']}")
    rows = payload["data"]
    if len(rows) >= RECORD_CAP:
        raise Truncated(f"response reached the {RECORD_CAP}-record cap and may be incomplete")
    records = []
    for row in rows:
        if row["cmdCode"] not in codes:
            raise ValueError(f"asked for {sorted(codes)}, received {row['cmdCode']}")
        # Keep totals only: other rows break the same trade down by transport mode,
        # customs procedure or second partner, and would double count it.
        if (row["motCode"], row["customsCode"], row["partner2Code"]) != (0, "C00", 0):
            continue
        records.extend(_records(row))
    return records


def _records(row: dict) -> Iterator[dict]:
    edition = EDITIONS.get(row["classificationCode"])
    if edition is None:
        raise ValueError(f"unsupported classification {row['classificationCode']}")
    flow, is_world = row["flowCode"], row["partnerCode"] == 0
    partner = SHARED_LABELS.get(row["partnerCode"], row["partnerISO"].strip())

    def record(variable: str, field: str, unit: str, basis: str, note: str) -> dict:
        return {
            "variable_id": variable, "entity_id": row["reporterISO"].strip(),
            "counterparty_id": "WLD" if is_world else partner,
            "hs_edition": edition, "product_code": row["cmdCode"], "period": str(row["period"]),
            "basis": basis, "value_original": json.dumps(row[field]), "unit_original": unit,
            "locator": f"data[reporter={row['reporterCode']},partner={row['partnerCode']},"
                       f"flow={flow},cmd={row['cmdCode']}].{field}",
            "extraction_method": "api", "notes": note}

    yield record(FLOWS[flow], "primaryValue", "USD", "reported",
                 f"{'CIF' if flow == 'M' else 'FOB'}; isReported={row['isReported']}; "
                 f"isAggregate={row['isAggregate']}")
    # Quantities are kept for total imports only. Comtrade shows a missing quantity as 0.
    if flow == "M" and is_world:
        if row["qtyUnitAbbr"] == "u" and row["qty"]:
            yield record("trade_import_quantity", "qty", "units",
                         "estimated" if row["isQtyEstimated"] else "reported",
                         f"isQtyEstimated={row['isQtyEstimated']}")
        if row["netWgt"]:
            yield record("trade_import_weight", "netWgt", "kg",
                         "estimated" if row["isNetWgtEstimated"] else "reported",
                         f"isNetWgtEstimated={row['isNetWgtEstimated']}")


def release_dates(reporter: int) -> dict[int, date]:
    """Latest release date of each year of annual data."""
    rows = http.get(f"{BASE}/getDA/C/A/HS", {"reporterCode": reporter}, api=True).json()["data"]
    dates: dict[int, date] = {}
    for row in rows:
        year, released = int(row["period"]), date.fromisoformat(row["lastReleased"][:10])
        dates[year] = max(released, dates.get(year, released))
    return dates


def select_codes(root: Path, selection: str, year: int) -> list[str]:
    """Codes valid in the year's HS edition: ``all``, ``subheadings`` or a comma-separated list."""
    if selection not in ("all", "subheadings"):
        return selection.split(",")
    edition = "HS2012" if year < 2017 else "HS2017" if year < 2022 else "HS2022"
    with open_store(root) as store:
        codes = [r["code"] for r in store.query(
            "SELECT code FROM hs_codes WHERE hs_edition = ? ORDER BY code", [edition])]
    return [c for c in codes if selection == "all" or len(c) == 6]


def collect(root: Path, operator: str, *, codes: list[str], year: int, flows: str = "M",
            reporter: int = 156, partner: int | None = 0, released: date | None = None,
            revise_reason: str | None = None) -> Iterator[dict[str, int]]:
    """Collect one year, saving after each request. ``partner=None`` means every partner.

    Batches that reach the record cap are split and requested again.
    """
    size = CODES_PER_REQUEST if partner is None else len(codes)
    batches = [codes[i:i + size] for i in range(0, len(codes), size)]
    while batches:
        batch = batches.pop(0)
        params = {"reporterCode": reporter, "period": year, "flowCode": flows,
                  "cmdCode": ",".join(batch), "motCode": 0, "customsCode": "C00",
                  "partner2Code": 0, "includeDesc": "true"}
        if partner is not None:
            params["partnerCode"] = partner
        response = http.get(f"{BASE}/preview/C/A/HS", params, api=True)
        try:
            records = parse(response.json(), set(batch))
        except Truncated:
            if len(batch) == 1:
                raise
            middle = len(batch) // 2
            batches[:0] = [batch[:middle], batch[middle:]]
            continue
        if not records:
            raise ValueError(f"Comtrade has no data for {params}")
        absent = sorted(set(batch) - {r["product_code"] for r in records})
        with open_store(root) as store:
            run_id = start_run(store, "comtrade", operator, **params, codes_without_data=absent)
            document_id = add_document(
                store, run_id, source_id="un_comtrade", url=str(response.url),
                title=f"UN Comtrade annual data, reporter {reporter}, {flows}, {year}, "
                      f"HS {params['cmdCode']}",
                content=response.content, media_type="application/json", publication_date=released)
            counts = add_observations(store, run_id, document_id, records, revise_reason)
        yield {**counts, "codes_without_data": absent}
