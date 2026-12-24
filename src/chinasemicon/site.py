"""Build the public website in ``docs/`` from verified records.

Every figure on the page is read from the database here; none is typed into the template.
Derived figures (shares, totals, index numbers) are calculated here and described on the page.
"""

import csv
import json
import math
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .store import Store

FIRST, LAST = 2014, 2026
YEARS = list(range(FIRST, LAST + 1))
FAB_EQUIPMENT = "848620"  # Machines for making semiconductor devices and integrated circuits
CHIPS = "8542"
MEMORY = "854232"
PERIODS = [(2014, 2017), (2018, 2021), (2022, 2026)]  # Filters for the list of milestones
# The main navigation, in order. A page still to be written uses the placeholder template.
SITE_PAGES = [
    {"file": "index.html", "name": "Home", "template": "index.html.j2"},
    {"file": "policy-progress.html", "name": "Policy & Progress",
     "template": "policy-progress.html.j2"},
    {"file": "post-shock-period.html", "name": "Post-Shock Period",
     "template": "post-shock-period.html.j2"},
    {"file": "legacy-memory-chips.html", "name": "Legacy and Memory Chip Industry",
     "template": "legacy-memory-chips.html.j2"},
    {"file": "case-studies.html", "name": "Case Studies", "template": "case-studies.html.j2"},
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
    MEMORY: ["KOR", "S19", "CHN", "JPN", "SGP", "MYS"],
}
PARTNER_NAMES = {"NLD": "Netherlands", "JPN": "Japan", "SGP": "Singapore", "MYS": "Malaysia",
                 "USA": "United States", "KOR": "South Korea", "S19": "Taiwan*",
                 "CHN": "China (re-imports)"}
# Chinese equipment makers, largest first, and foreign equipment makers.
MAKERS = {"CO_NAURA": "NAURA", "CO_AMEC": "AMEC", "CO_ACMR_SH": "ACM Research (Shanghai)",
          "CO_PIOTECH": "Piotech", "CO_HWATSING": "Hwatsing"}
FOREIGN = {"CO_AMAT": "Applied Materials", "CO_LAM": "Lam Research", "CO_TEL": "Tokyo Electron",
           "CO_KLA": "KLA", "CO_ASML": "ASML"}
FOUNDRIES = {"CO_SMIC": "SMIC", "CO_HUAHONG": "Hua Hong"}
DESIGN_SOFTWARE = {"CO_CADENCE": "Cadence (United States)", "CO_SYNOPSYS": "Synopsys (United States)",
                   "CO_EMPYREAN": "Empyrean (China)"}
CAPACITY = {"fab_capacity_share_logic_28": "Logic chips, 28 nm and above (legacy)",
            "fab_capacity_share_nand": "NAND flash memory",
            "fab_capacity_share_dram": "DRAM memory",
            "fab_capacity_share_logic_10_22": "Logic chips, 10–22 nm",
            "fab_capacity_share_logic_10": "Logic chips, below 10 nm"}


class _Reader:
    """Reads series and remembers which observations the page uses."""

    def __init__(self, store: Store, preview: bool):
        self.store = store
        self.preview = preview
        self.used: dict[str, dict] = {}

    def rows(self, condition: str, params: list, entity: str = "CHN",
             period: str = r"\d{4}") -> list[dict]:
        """Matching observations. An unchecked one stops the build; a flagged one is left out."""
        found = self.store.query(
            "SELECT o.*, s.name_en AS source_name, d.title_original AS document_title "
            "FROM current_observations o JOIN sources s USING (source_id) "
            "JOIN documents d USING (document_id) "
            f"WHERE entity_id = ? AND regexp_full_match(period, ?) AND {condition} "
            "ORDER BY period, product_code", [entity, period, *params])
        if not self.preview:
            if waiting := [r["period"] for r in found if r["verification_status"] == "unverified"]:
                raise ValueError(f"{entity} {params}: not yet verified for {sorted(set(waiting))}")
            found = [r for r in found
                     if r["verification_status"] in ("source_checked", "corroborated")]
        self.used |= {r["observation_id"]: r for r in found}
        return found

    def series(self, variable: str, product: str | None = None, partner: str | None = None,
               entity: str = "CHN") -> dict[int, dict]:
        return {r["reporting_year"]: r for r in self.rows(
            "variable_id = ? AND product_code IS NOT DISTINCT FROM ? "
            "AND counterparty_id IS NOT DISTINCT FROM ?", [variable, product, partner], entity)}

    def imports_from(self, partner: str, product: str) -> dict[int, list[dict]]:
        """Imports from one partner. The source is read by subheading, so a heading is a sum."""
        found: dict[int, list[dict]] = {}
        for r in self.rows(
                "variable_id = 'trade_import_value' AND counterparty_id = ? "
                "AND starts_with(product_code, ?) AND length(product_code) = 6", [partner, product]):
            found.setdefault(r["reporting_year"], []).append(r)
        return found


def _require_complete(name: str, series: dict[int, dict], last: int) -> None:
    if missing := [y for y in range(FIRST, last + 1) if y not in series]:
        raise ValueError(f"{name}: no verified figure for {missing}")


def _line(name: str, rows: dict[int, dict | list[dict]], scale: int = 1,
          base: dict[int, dict] | None = None, percent_of: dict[int, dict] | None = None,
          years: list[int] = YEARS) -> dict:
    """One series over all years: values, None where nothing was found, and the source links.

    ``base`` turns values into an index (first year = 100) and ``percent_of`` into shares.
    """
    values, links = [], []
    for year in years:
        found = rows.get(year)
        found = found if isinstance(found, list) else [found] if found else []
        if not found:
            values.append(None)
            links.append(None)
            continue
        value = sum((r["value"] for r in found), Decimal(0))
        if percent_of:
            value = value / percent_of[year]["value"] * 100
        elif base:
            value = value / base[FIRST]["value"] * 100
        values.append(float(value / scale))
        links.append({"url": found[0]["source_url"], "published": found[0]["publication_date"]})
    return {"name": name, "values": values, "links": links}


def _latest(line: dict, years: list[int] = YEARS) -> dict:
    """The first and last figures of a series, with their years."""
    known = [(y, v, k) for y, v, k in zip(years, line["values"], line["links"], strict=True)
             if v is not None]
    if not known:
        raise ValueError(f"{line['name']}: no verified figure")
    return {"first_year": known[0][0], "first": known[0][1],
            "year": known[-1][0], "value": known[-1][1], "url": known[-1][2]["url"]}


def _chart(kind: str, title: str, lines: list[dict], unit: str = "", places: int = 1,
           top: float | None = None) -> dict:
    """What the browser needs to draw a chart, with a round scale."""
    columns = list(zip(*(line["values"] for line in lines), strict=True))
    top = top or max(sum(v or 0 for v in c) if kind == "stack" else max(v or 0 for v in c)
                     for c in columns)
    low = min(0, *(v or 0 for c in columns for v in c))
    size = 10 ** math.floor(math.log10((top - low) / 4))
    step = next(size * n for n in (1, 2, 2.5, 5, 10) if size * n * 5 >= top - low)
    return {"kind": kind, "title": title, "unit": unit, "places": places, "step": step,
            "min": step * math.floor(low / step), "max": step * math.ceil(top / step),
            "series": [{k: line[k] for k in ("name", "values")} for line in lines]}


def _total(lines: list[dict]) -> dict:
    """The sum of several series in the years for which all of them have a figure."""
    values = [None if None in c else sum(c)
              for c in zip(*(line["values"] for line in lines), strict=True)]
    return {"name": "Total", "values": values, "links": [None if v is None else {"url": ""}
                                                       for v in values]}


def _tokyo_electron(read: _Reader) -> dict[int, dict]:
    """China's share of Tokyo Electron's equipment sales, calculated for each fiscal year.

    Until fiscal 2023 the company printed annual sales of its equipment segment by region.
    Since then it has one segment and prints sales by region for each quarter.
    """
    entity = "CO_TEL"
    annual = read.series("revenue_from_china_jpy", entity=entity)
    segment = read.series("equipment_segment_sales_jpy", entity=entity)
    whole = read.series("revenue_jpy", entity=entity)
    quarters: dict[int, list[dict]] = {}
    for r in read.rows("variable_id = ?", ["revenue_from_china_jpy"], entity, r"\d{4}-Q[1-4]"):
        quarters.setdefault(r["reporting_year"], []).append(r)
    result = {}
    for year in YEARS:
        if year in annual and year in segment:
            china, total, row = annual[year]["value"], segment[year]["value"], annual[year]
        elif len(quarters.get(year, [])) == 4 and year in whole:
            row = quarters[year][0]
            china, total = sum(r["value"] for r in quarters[year]), whole[year]["value"]
        else:
            continue
        result[year] = {"china": row | {"value": china}, "share": row | {"value": china / total * 100}}
    return result


def collect(store: Store, preview: bool = False) -> dict:
    """Everything the page shows, with the observations behind it."""
    read = _Reader(store, preview)

    # Trade and output: complete series, so a gap is an error.
    output = read.series("ic_output")
    imports = read.series("trade_import_value", CHIPS, "WLD")
    exports = read.series("trade_export_value", CHIPS, "WLD")
    machines = read.series("trade_import_value", FAB_EQUIPMENT, "WLD")
    memory = read.series("trade_import_value", MEMORY, "WLD")
    memory_exports = read.series("trade_export_value", MEMORY, "WLD")
    latest = max(machines)
    for name, series in [("ic_output", output), ("chip imports", imports),
                         ("chip exports", exports), ("equipment imports", machines),
                         ("memory imports", memory), ("memory exports", memory_exports)]:
        _require_complete(name, series, latest)

    def partners(product: str, world: dict[int, dict]) -> list[dict]:
        # A year without a row means that the source records no trade, not zero trade.
        return [_line(PARTNER_NAMES[code], read.imports_from(code, product), percent_of=world)
                for code in PARTNERS[product]]

    lines = {
        "index": [_line("Machine imports", machines, base=machines),
                  _line("Chip output", output, base=output)],
        "origin_machines": partners(FAB_EQUIPMENT, machines),
        "origin_chips": partners(CHIPS, imports),
        "origin_memory": partners(MEMORY, memory),
        "trade": [_line("Imports", imports, 10**9), _line("Exports", exports, 10**9)],
        "memory": [_line("Imports", memory, 10**9), _line("Exports", memory_exports, 10**9)],
        "machines": [_line("Imports", machines, 10**9)],
        "output": [_line("Output", output, 10**9)],
        "node": [_line("SMIC", read.series("node_revenue_share_28nm", entity="CO_SMIC"))],
        "capacity": [_line(name, read.series("wafer_capacity", entity=code), 1000)
                     for code, name in FOUNDRIES.items()],
        "utilisation": [_line(name, read.series("capacity_utilisation", entity=code))
                        for code, name in FOUNDRIES.items()],
        "world_capacity": [_line("Mainland China", read.series("fab_capacity_share"))],
        "demand": [_line("Purchases", read.series("equipment_sales"), 10**9)],
        "revenue": [_line(name, read.series("revenue", entity=code), 10**9)
                    for code, name in MAKERS.items()],
        "research": [_line(name, read.series("rnd_expenditure", entity=code), 10**9)
                     for code, name in MAKERS.items()],
    }
    tokyo = _tokyo_electron(read)
    lines["foreign"] = [
        _line(name, {y: v["share"] for y, v in tokyo.items()} if code == "CO_TEL"
              else read.series("revenue_from_china_share", entity=code))
        for code, name in FOREIGN.items()]
    lines["foreign_sales"] = [
        _line(f"{FOREIGN[code]}, {unit}", {y: v["china"] for y, v in tokyo.items()}
              if code == "CO_TEL" else read.series("revenue_from_china_usd", entity=code), 10**9)
        for code, unit in [("CO_AMAT", "US$ billion"), ("CO_LAM", "US$ billion"),
                           ("CO_TEL", "¥ billion"), ("CO_KLA", "US$ billion")]]
    for name, group in lines.items():
        for line in group:
            if name != "foreign_sales":
                _latest(line)  # Stops the build if a series is empty.

    totals = {k: _total(lines[k]) for k in ("revenue", "research")}
    both = [y for y, a, b in zip(YEARS, totals["revenue"]["values"], totals["research"]["values"],
                                 strict=True) if a and b]
    intensity = {y: totals["research"]["values"][y - FIRST] / totals["revenue"]["values"][y - FIRST]
                 * 100 for y in both}
    dram = read.rows("variable_id = 'dram_market_share'", [], "CO_CXMT", r"\d{4}-Q[1-4]")
    if not dram:
        raise ValueError("dram_market_share: no verified figure")

    def bar(name: str, row: dict) -> dict:
        return {"name": name, "value": float(row["value"]), "url": row["source_url"],
                "year": row["reporting_year"]}

    unchecked = "" if preview else " WHERE checked_by IS NOT NULL"
    events = store.query(f"SELECT * FROM policy_events{unchecked} ORDER BY event_date")
    for event in events:
        event["track_name"] = TRACKS[event["track"]]
        event["period"] = next(f"{a}–{b}" for a, b in PERIODS
                               if a <= event["event_date"].year <= b)
    barriers = store.query(
        "SELECT b.*, d.source_url, d.title_original, d.publication_date FROM substitution_barriers b "
        f"JOIN documents d USING (document_id){unchecked} ORDER BY position")

    charts = {
        "index": _chart("line", "Index of chip output and of chipmaking machine imports",
                        lines["index"], places=0),
        "trade": _chart("line", "China’s imports and exports of integrated circuits",
                        lines["trade"], " billion"),
        "memory": _chart("line", "China’s imports and exports of memory chips",
                         lines["memory"], " billion"),
        "machines": _chart("bar", "China’s imports of chipmaking machines", lines["machines"],
                           " billion"),
        "output": _chart("bar", "Integrated circuits produced in China", lines["output"], " billion"),
        "node": _chart("bar", "SMIC’s revenue from 28 nm and below", lines["node"], "%"),
        "capacity": _chart("line", "Wafer capacity of SMIC and Hua Hong", lines["capacity"],
                           " thousand", places=0),
        "demand": _chart("bar", "Purchases of chipmaking equipment in China", lines["demand"],
                         " billion"),
        "revenue": _chart("stack", "Revenue of five Chinese equipment makers", lines["revenue"],
                          " billion", places=2),
        "research": _chart("line", "R&D spending", lines["research"], " billion", places=2),
        # The basis of Tokyo Electron's share changes after fiscal 2023, so its line is cut there.
        "foreign": _chart("line", "China’s share of sales in per cent", lines["foreign"], "%")
                   | {"breaks": {FOREIGN["CO_TEL"]: 2024}},
        **{k: _chart("line", "Share of imports in per cent", lines[k], "%", top=40)
           for k in ("origin_machines", "origin_chips", "origin_memory")},
    }
    return {
        "preview": preview, "latest": latest, "lines": lines, "charts": charts,
        "last": {k: _latest(v[0]) for k, v in lines.items() if k != "foreign_sales"}
                | {"exports": _latest(lines["trade"][1]),
                   "memory_exports": _latest(lines["memory"][1]),
                   "revenue_total": _latest(totals["revenue"]),
                   "research_total": _latest(totals["research"]),
                   "foreign_all": {code: _latest(line) for code, line in
                                   zip(FOREIGN, lines["foreign"], strict=True)}},
        "totals": totals, "intensity": intensity,
        "world_capacity": [bar(str(y), r) | {"basis": r["basis"]}
                           for y, r in read.series("fab_capacity_share").items()],
        "technology": [bar(name, r) for variable, name in CAPACITY.items()
                       for r in read.series(variable).values()],
        "software": [bar(name, r) for code, name in DESIGN_SOFTWARE.items()
                     for r in read.series("eda_market_share", partner="CHN", entity=code).values()],
        "localisation": [bar(str(y), r) for y, r in read.series("equipment_localisation").items()],
        "dram": bar("CXMT", dram[-1]) | {"period": dram[-1]["period"]},
        "units": _units(read),
        "implied_base": _implied_bases(output), "chained_output": _chained_growth(output),
        "published": imports[latest]["publication_date"],
        "events": events, "barriers": barriers, "used": list(read.used.values()),
    }


def _units(read: _Reader) -> dict:
    """Machines, or process chambers, produced and sold by each Chinese equipment maker."""
    makers = []
    for code, name in MAKERS.items():
        for kind, label in (("units", "machines"), ("chambers", "process chambers")):
            made = read.series(f"equipment_{kind}_produced", entity=code)
            sold = read.series(f"equipment_{kind}_sold", entity=code)
            if made:
                makers.append({"name": name, "unit": label, "made": made, "sold": sold})
    if not makers:
        raise ValueError("equipment_units_produced: no verified figure")
    first = min(min(m["made"]) for m in makers)
    last = max(max(m["made"]) for m in makers)
    return {"makers": makers, "years": list(range(first, last + 1))}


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
    """Write every page in ``SITE_PAGES`` and the data files that visitors can download."""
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
    barrier_columns = ["barrier_id", "area", "title_en", "summary", "quote_original",
                       "title_original", "source_url", "publication_date", "locator", "checked_by"]
    _write_csv(docs / "data" / "barriers.csv", barrier_columns, page["barriers"])

    # Four pages have their own collectors, which use the helpers above.
    from . import case_page, legacy_page, policy_page, shock_page
    policy = policy_page.collect(store, preview)
    shock = shock_page.collect(store, preview)
    legacy = legacy_page.collect(store, preview)
    case = case_page.collect(store, preview)
    _write_csv(docs / "data" / "policy-progress-observations.csv", columns, policy["used"])
    _write_csv(docs / "data" / "post-shock-observations.csv", columns, shock["used"])
    _write_csv(docs / "data" / "legacy-memory-observations.csv", columns, legacy["used"])
    for firm, used in case["used_by_firm"].items():
        _write_csv(docs / "data" / f"case-studies-{firm}.csv", columns, used)
    for name, rows in (policy["downloads"] | shock["downloads"] | legacy["downloads"]
                       | case["downloads"]).items():
        _write_csv(docs / "data" / f"{name}.csv", list(rows[0]), rows)

    env = Environment(loader=FileSystemLoader(store.root / "site"), autoescape=True,
                      undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    env.filters["num"] = _one_decimal
    env.filters["decimals"] = lambda v, places: f"{_rounded(v, places):,}"
    env.filters["short"] = lambda v: _one_decimal(v).removesuffix(".0")
    env.filters["whole"] = lambda v: f"{_rounded(v, 0):,}"
    env.filters["signed"] = lambda v: f"{_rounded(v, 1):+,}".replace("-", "−")
    env.filters["pairs"] = lambda values: [(v, v) for v in values]
    env.filters["day"] = lambda d: f"{d.day} {d:%B %Y}"
    home = {**page, "tracks": TRACKS, "all_years": YEARS,
            "periods": [f"{a}–{b}" for a, b in PERIODS]}
    for item in SITE_PAGES:
        values = {"policy-progress.html.j2": policy,
                  "post-shock-period.html.j2": shock,
                  "legacy-memory-chips.html.j2": legacy,
                  "case-studies.html.j2": case}.get(item["template"], home)
        html = env.get_template(item["template"]).render(
            **values | {"site_pages": SITE_PAGES, "published": page["published"],
                        "chart_data": _json(values["all_years"], values["charts"]),
                        "current": item["file"], "name": item["name"]})
        (docs / item["file"]).write_text(html, encoding="utf-8")
    return docs / "index.html"


def _json(years: list[int], charts: dict) -> str:
    """Chart data for the page. "<" is escaped so that no value can close the script element."""
    return json.dumps({"years": years, "charts": charts}, ensure_ascii=False,
                      separators=(",", ":")).replace("<", "\\u003c")


def _rounded(value: float, places: int) -> Decimal:
    """Round halves up, as the browser does, so the text and the charts agree."""
    return Decimal(repr(value)).quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)


def _one_decimal(value: float) -> str:
    return f"{_rounded(value, 1):,}"


def _write_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, columns, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: f"{v.normalize():f}" if isinstance(v, Decimal) else v
                             for k, v in row.items()})
