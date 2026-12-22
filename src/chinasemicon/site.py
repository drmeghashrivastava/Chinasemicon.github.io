"""Build the public website in ``docs/`` from verified records.

Every figure on the page is read from the database here; none is typed into the template.
Derived figures (shares, index numbers) are calculated here and described on the page.
"""

import csv
import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .store import Store

FIRST, LAST = 2014, 2026
FAB_EQUIPMENT = "848620"  # Machines for making semiconductor devices and integrated circuits
CHIPS = "8542"
PHASES = [
    {"id": "1", "numeral": "I", "start": 2014, "end": 2017,
     "title": "Industrial expansion before major restrictions",
     "text": "Domestic capacity-building, foreign dependence and integration into global "
             "supply chains before large-scale US technology restrictions."},
    {"id": "2", "numeral": "II", "start": 2018, "end": 2021,
     "title": "The emergence of geopolitical and technological restrictions",
     "text": "The US–China technology conflict, restrictions on Chinese technology firms, "
             "early export controls and the first supply-chain restructuring."},
    {"id": "3", "numeral": "III", "start": 2022, "end": 2026,
     "title": "Intensified restrictions and the drive for self-reliance",
     "text": "The period after the October 2022 controls. Domestic substitution, technological "
             "progress, restructuring and continuing dependence are examined."},
]
TRACKS = {
    "china_industrial": "Chinese industrial policy",
    "us_measure": "US measures",
    "allied_control": "Dutch and Japanese controls",
    "china_control": "Chinese export controls",
}
# Partners shown for each product, in the order of the page. Codes are UN Comtrade's.
PARTNERS = {
    FAB_EQUIPMENT: ["NLD", "JPN", "SGP", "MYS", "USA", "KOR"],
    CHIPS: ["S19", "KOR", "CHN", "JPN", "USA", "MYS"],
}
PARTNER_NAMES = {"NLD": "Netherlands", "JPN": "Japan", "SGP": "Singapore", "MYS": "Malaysia",
                 "USA": "United States", "KOR": "South Korea", "S19": "Taiwan*",
                 "CHN": "China (re-imports)"}


class _Reader:
    """Reads series and remembers which observations the page uses."""

    def __init__(self, store: Store, preview: bool):
        self.store = store
        self.view = "current_observations" if preview else "publishable_observations"
        self.used: dict[str, dict] = {}

    def _rows(self, condition: str, params: list) -> list[dict]:
        rows = self.store.query(
            "SELECT o.*, s.name_en AS source_name, d.title_original AS document_title "
            f"FROM {self.view} o JOIN sources s USING (source_id) JOIN documents d USING (document_id) "
            f"WHERE entity_id = 'CHN' AND length(period) = 4 AND {condition} "
            "ORDER BY period, product_code", params)
        self.used |= {r["observation_id"]: r for r in rows}
        return rows

    def series(self, variable: str, product: str | None = None,
               partner: str | None = None) -> dict[int, dict]:
        return {r["reporting_year"]: r for r in self._rows(
            "variable_id = ? AND product_code IS NOT DISTINCT FROM ? "
            "AND counterparty_id IS NOT DISTINCT FROM ?", [variable, product, partner])}

    def imports_from(self, partner: str, product: str) -> dict[int, Decimal]:
        """Imports from one partner. The source is read by subheading, so a heading is a sum."""
        totals: dict[int, Decimal] = {}
        for r in self._rows(
                "variable_id = 'trade_import_value' AND counterparty_id = ? "
                "AND starts_with(product_code, ?) AND length(product_code) = 6", [partner, product]):
            totals[r["reporting_year"]] = totals.get(r["reporting_year"], Decimal(0)) + r["value"]
        return totals


def _require_complete(name: str, series: dict[int, dict], last: int) -> None:
    if missing := [y for y in range(FIRST, last + 1) if y not in series]:
        raise ValueError(f"{name}: no verified figure for {missing}")


def collect(store: Store, preview: bool = False) -> dict:
    """Everything the page shows, with the observations behind it."""
    read = _Reader(store, preview)
    output = read.series("ic_output")
    imports = read.series("trade_import_value", CHIPS, "WLD")
    exports = read.series("trade_export_value", CHIPS, "WLD")
    equipment = read.series("trade_import_value", FAB_EQUIPMENT, "WLD")
    latest = max(equipment)
    for name, series in [("ic_output", output), ("chip imports", imports),
                         ("chip exports", exports), ("equipment imports", equipment)]:
        _require_complete(name, series, latest)
    years = list(range(FIRST, latest + 1))

    def values(series: dict[int, dict], scale: int) -> list[float]:
        return [float(series[y]["value"] / scale) for y in years]

    def index(series: dict[int, dict]) -> list[float]:
        return [float(series[y]["value"] / series[FIRST]["value"] * 100) for y in years]

    def shares(product: str, world: dict[int, dict]) -> list[dict]:
        result = []
        for code in PARTNERS[product]:
            partner = read.imports_from(code, product)
            # A year without a row means that the source records no trade, not zero trade.
            result.append({"code": code, "name": PARTNER_NAMES[code], "values": [
                float(partner[y] / world[y]["value"] * 100) if y in partner else None
                for y in years]})
        return result

    events = store.query(
        "SELECT * FROM policy_events" + ("" if preview else " WHERE checked_by IS NOT NULL")
        + " ORDER BY event_date")
    for event in events:
        event["track_name"] = TRACKS[event["track"]]
        event["phase"] = next(p["id"] for p in PHASES
                              if p["start"] <= event["event_date"].year <= p["end"])

    counts = store.query(
        "SELECT count(*) FILTER (verification_status IN ('source_checked', 'corroborated')) AS verified, "
        "count(*) FILTER (verification_status = 'flagged') AS flagged, "
        "count(DISTINCT document_id) FILTER (verification_status IN ('source_checked', "
        "'corroborated')) AS documents FROM current_observations")[0]
    return {
        "preview": preview, "years": years, "latest": latest,
        "output": values(output, 10**9),
        "imports": values(imports, 10**9), "exports": values(exports, 10**9),
        "equipment": values(equipment, 10**9),
        "output_index": index(output), "equipment_index": index(equipment),
        "shares": {"equipment": shares(FAB_EQUIPMENT, equipment), "chips": shares(CHIPS, imports)},
        "implied_base": _implied_bases(output), "chained_output": _chained_growth(output),
        "sources": {"output": _links(output), "imports": _links(imports),
                    "exports": _links(exports), "equipment": _links(equipment)},
        "events": events, "counts": counts, "used": list(read.used.values()),
    }


def _links(series: dict[int, dict]) -> dict[int, dict]:
    return {y: {"url": r["source_url"], "published": r["publication_date"]}
            for y, r in series.items()}


def _growth(row: dict) -> Decimal:
    """The growth rate that NBS printed: the last cell of the table row in ``text_original``."""
    return Decimal(row["text_original"].split("|")[-1].strip())


def _chained_growth(output: dict[int, dict]) -> float:
    """How many times its first-year level output reaches by NBS's own annual growth rates."""
    factor = Decimal(1)
    for year in sorted(output)[1:]:
        factor *= 1 + _growth(output[year]) / 100
    return float(factor)


def _implied_bases(output: dict[int, dict]) -> list[dict]:
    """Years whose first-published output differs from the base of the next year's growth rate."""
    found = []
    for year, row in output.items():
        if (following := output.get(year + 1)) is None:
            continue
        implied = following["value"] / (1 + _growth(following) / 100)
        gap = (implied / row["value"] - 1) * 100
        if abs(gap) > 1:
            found.append({"year": year, "published": float(row["value"] / 10**9),
                          "implied": float(implied / 10**9), "gap": float(gap)})
    return found


def build(store: Store, preview: bool = False) -> Path:
    """Write ``docs/index.html`` and the data files that visitors can download."""
    page = collect(store, preview)
    docs = store.root / "docs"
    (docs / "data").mkdir(parents=True, exist_ok=True)

    columns = ["observation_id", "variable_id", "entity_id", "counterparty_id", "hs_edition",
               "product_code", "reporting_year", "period", "basis", "value", "unit",
               "value_original", "unit_original", "source_name", "document_title", "source_url",
               "publication_date", "locator", "extraction_method", "verification_status", "notes"]
    _write_csv(docs / "data" / "home-observations.csv", columns, page["used"])
    event_columns = ["event_id", "event_date", "date_basis", "published_on", "track", "issuer",
                     "title_en", "title_original", "summary", "segments", "page_url", "locator",
                     "checked_by"]
    _write_csv(docs / "data" / "policy-milestones.csv", event_columns, page["events"])

    chart_keys = ["years", "output", "imports", "exports", "output_index", "equipment_index",
                  "shares"]
    # "<" is escaped so that no value can close the script element.
    chart_data = json.dumps({k: page[k] for k in chart_keys} | {"last": LAST, "phases": [
        {k: p[k] for k in ("numeral", "start", "end")} for p in PHASES]},
        ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")

    env = Environment(loader=FileSystemLoader(store.root / "site"), autoescape=True,
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    env.filters["num"] = _one_decimal
    env.filters["day"] = lambda d: f"{d.day} {d:%B %Y}"
    html = env.get_template("index.html.j2").render(
        **page, phases=PHASES, tracks=TRACKS, chart_data=chart_data,
        all_years=list(range(FIRST, LAST + 1)))
    target = docs / "index.html"
    target.write_text(html, encoding="utf-8")
    return target


def _one_decimal(value: float) -> str:
    """Round half up, as browsers do, so that the text and the charts agree."""
    return f"{Decimal(repr(value)).quantize(Decimal('0.1'), ROUND_HALF_UP):,}"


def _write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, columns, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: f"{v.normalize():f}" if isinstance(v, Decimal) else v
                             for k, v in row.items()})
