"""Collect the figures for the Legacy and Memory Chip Industry page (2018–2026) from verified records.

"Legacy" follows the rule for the US CHIPS Act: logic chips of the 28 nm generation or older. The five
legacy makers here produce at 40 nm and above. SMIC makes both kinds, so it appears only in the
comparison of volume and price. "Memory" means the whole memory industry, because YMTC has passed the
legacy line of 128 layers.
"""

from decimal import Decimal

from .policy_page import _checked
from .shock_page import CUMULATIVE, FIRST, LAST, YEARS, _exact, _ratio
from .site import _chart, _line, _Reader
from .store import Store

LEGACY = {"CO_HUAHONG": "Hua Hong", "CO_NEXCHIP": "Nexchip", "CO_CRMICRO": "CR Micro",
          "CO_SILAN": "Silan", "CO_UNT": "United Nova"}
MAKERS = {"CO_CXMT": "CXMT", "CO_YMTC": "YMTC"}  # memory made in their own plants
DESIGNERS = {"CO_GIGADEVICE": "GigaDevice", "CO_PUYA": "Puya", "CO_DOSILICON": "Dosilicon",
             "CO_GIANTEC": "Giantec"}  # memory designed by them and made by foundries
FIRMS = LEGACY | MAKERS | DESIGNERS
NAMES = FIRMS | {"CO_SMIC": "SMIC"}
PRODUCTS = {
    "CO_HUAHONG": "Foundry: power, embedded memory, analog", "CO_NEXCHIP": "Foundry: display drivers",
    "CO_CRMICRO": "Power chips and sensors", "CO_SILAN": "Power chips and circuits",
    "CO_UNT": "Foundry: power chips", "CO_CXMT": "DRAM", "CO_YMTC": "NAND flash",
    "CO_GIGADEVICE": "NOR flash, DRAM, controllers", "CO_PUYA": "NOR flash, EEPROM, controllers",
    "CO_DOSILICON": "Small NAND flash, DRAM", "CO_GIANTEC": "EEPROM"}
TARIFF = "E2025-12-s301chips"  # the US tariff on Chinese chips
BASE = 2020  # first year in which all five legacy makers have accounts
GROUPS = {  # buyers whose purchases are printed for each company of the group
    "YMTC": ("CO_YMTC", ("CO_YMTC_TECH", "CO_XMC")),
    "Hua Hong": ("CO_HUAHONG", ("CO_HH_WUXI", "CO_HH_WUXI_MFG", "CO_HH_HLIC", "CO_HH_HLMC",
                                "CO_HH_CHENGDU")),
    "SMIC": ("CO_SMIC", ("CO_SMIC_SH", "CO_SMIC_BJ", "CO_SMIC_SZ", "CO_SMIC_NORTH",
                         "CO_SMIC_SOUTH", "CO_SMIC_JC"))}
TOOLMAKERS = {"CO_HWATSING": "Hwatsing", "CO_PIOTECH": "Piotech", "CO_ACMR_SH": "ACM Shanghai"}


def _sold(read: _Reader, supplier: str, parts_first: bool = False) -> dict[str, dict[int, dict]]:
    """Sales of a supplier to each group of buyers. 

    A prospectus prints a total for the group, later reports only the companies of it. A total can
    include research centres, so a series over several years uses the companies (``parts_first``).
    """
    rows = read.rows("variable_id = 'sales_to_customer'", [], supplier)
    result = {}
    for buyer, (group, parts) in GROUPS.items():
        years: dict[int, dict] = {}
        for year in sorted({r["reporting_year"] for r in rows}):
            found = [r for r in rows if r["reporting_year"] == year]
            choices = [[r for r in found if r["counterparty_id"] == group],
                       [r for r in found if r["counterparty_id"] in parts]]
            chosen = choices[parts_first] or choices[not parts_first]
            if chosen:
                years[year] = chosen[0] | {"value": sum((r["value"] for r in chosen), Decimal(0))}
        result[buyer] = years
    return result


def _chain(name: str, changes: dict[int, dict], start: int) -> dict:
    """An index built from printed yearly changes: 100 in ``start``, then multiplied year by year."""
    rows, level = {start: changes[min(changes)] | {"value": 100.0}}, 100.0
    for year in range(start + 1, max(changes) + 1):
        level *= 1 + float(changes[year]["value"]) / 100
        rows[year] = changes[year] | {"value": level}
    return _exact(name, rows)


def _totals(name: str, rows: dict[str, dict[int, dict]], codes: dict[str, str]) -> dict:
    """The sum of several companies in the years for which every one has a figure."""
    return {"name": name, "links": [None] * len(YEARS), "values": [
        float(sum(rows[c][y]["value"] for c in codes)) / 1e9 if all(y in rows[c] for c in codes) else None
        for y in YEARS]}


def _firms(read: _Reader, revenue: dict, profit: dict) -> list[dict]:
    """One row per company: revenue from the first year found to the last, and the first nine months of 2026."""
    result = []
    for code, name in FIRMS.items():
        start = min(revenue[code])
        latest = {}
        for key, variable in (("revenue", "revenue"), ("profit", "net_profit_parent")):
            rows = {r["period"]: r for r in read.rows("variable_id = ?", [variable], code, r"202[56]-9M")}
            if CUMULATIVE in rows:  # YMTC has published nothing beyond March 2026
                latest[key] = [float(rows[p]["value"]) / 1e9 for p in ("2025-9M", CUMULATIVE)]
                latest["url"] = rows[CUMULATIVE]["source_url"]
        first, last = revenue[code][start], revenue[code][LAST]
        result.append({
            "name": name, "group": "Legacy chips" if code in LEGACY else
            "Memory, own plants" if code in MAKERS else "Memory, design only",
            "makes": PRODUCTS[code], "start": start, "times": float(last["value"] / first["value"]),
            **{key: {"value": float(row["value"]) / 1e9, "url": row["source_url"]} for key, row in
               (("before", first), ("after", last), ("profit", profit[code][LAST]))},
            "url": latest.get("url"),
            "growth": (latest["revenue"][1] / latest["revenue"][0] - 1) * 100 if latest else None,
            "recent_profit": latest["profit"][1] if latest else None})
    return result


def collect(store: Store, preview: bool = False) -> dict:
    """Everything the page shows, with the observations behind it."""
    read = _Reader(store, preview)

    def get(variable: str, code: str) -> dict[int, dict]:
        return {y: r for y, r in read.series(variable, entity=code).items() if FIRST <= y <= LAST}

    revenue = {c: get("revenue", c) for c in FIRMS}
    profit = {c: get("net_profit_parent", c) for c in FIRMS}
    rate = get("exchange_rate_usd", "CHN")
    # Hua Hong's accounts in yuan begin in 2020. The two years before are converted here, not in the
    # database, and drawn as a separate line because they follow Hong Kong accounting rules.
    shown = {c: dict(rows) for c, rows in revenue.items()}
    earned = {c: dict(rows) for c, rows in profit.items()}
    for target, variable in ((shown, "revenue_usd"), (earned, "net_profit_parent_usd")):
        for year, row in get(variable, "CO_HUAHONG").items():
            if year < BASE:
                target["CO_HUAHONG"][year] = row | {"value": row["value"] * rate[year]["value"]}

    evidence = _checked(store, "chip_evidence", preview, "position")
    for r in evidence:
        r["company"] = NAMES.get(r["entity_id"], "")
    of_kind = {k: [r for r in evidence if r["kind"] == k] for k in
               ("definition", "restriction", "technology", "domestic_supply", "limit", "cause")}
    if missing := [k for k, rows in of_kind.items() if not rows]:
        raise ValueError(f"Legacy and Memory: no checked record of {missing}")

    sold = {c: get("wafers_sold", c) for c in ("CO_HUAHONG", "CO_SMIC")}
    price = {c: get("wafer_price", c) for c in sold}
    foundry = get("foundry_revenue", "CO_HUAHONG")
    for year, row in foundry.items():  # printed until 2022, afterwards revenue divided by wafers
        price["CO_HUAHONG"].setdefault(year, row | {
            "value": row["value"] / sold["CO_HUAHONG"][year]["value"]})
    tools = {c: _sold(read, c) for c in TOOLMAKERS}
    polishing, wafers = _sold(read, "CO_HWATSING", parts_first=True), _sold(read, "CO_NSIG")
    # The prospectus total of Hua Hong for 2019 and 2020 cannot be split into its companies.
    polishing["Hua Hong"] = {y: r for y, r in polishing["Hua Hong"].items() if y >= 2021}
    bought = {r["reporting_year"]: r for r in read.rows(
        "variable_id = 'purchases_from_supplier'", [], "CO_GIGADEVICE")}
    research = {c: get("rnd_expenditure", c) for c in (*MAKERS, "CO_HUAHONG", "CO_NEXCHIP")}

    lines = {
        "index": [_totals("Five legacy chip makers", revenue, LEGACY),
                  _totals("CXMT and YMTC", revenue, MAKERS)],
        "legacy_revenue": [_line(n, shown[c], 10**9, years=YEARS) for c, n in LEGACY.items()],
        "memory_revenue": [_line(n, revenue[c], 10**9, years=YEARS) for c, n in MAKERS.items()],
        "design_revenue": [_line(n, get("memory_chip_revenue", c) if c == "CO_GIGADEVICE" else revenue[c],
                                 10**9, years=YEARS) for c, n in DESIGNERS.items()],
        "legacy_profit": [_line(n, earned[c], 10**9, years=YEARS) for c, n in LEGACY.items()],
        "memory_profit": [_line(n, profit[c], 10**9, years=YEARS) for c, n in MAKERS.items()],
        "design_profit": [_line(n, profit[c], 10**9, years=YEARS) for c, n in DESIGNERS.items()],
        "sold": [_line(NAMES[c], rows, 10**6, years=YEARS) for c, rows in sold.items()],
        "price": [_line(NAMES[c], rows, years=YEARS) for c, rows in price.items()],
        "ddr": [_chain("Price", get("ddr_price_change", "CO_CXMT"), 2022),
                _chain("Volume", get("ddr_volume_change", "CO_CXMT"), 2022)],
        "lpddr": [_chain("Price", get("lpddr_price_change", "CO_CXMT"), 2022),
                  _chain("Volume", get("lpddr_volume_change", "CO_CXMT"), 2022)],
        "nand": [_chain("Price", get("nand_price_change", "CO_YMTC"), 2023),
                 _chain("Volume", get("nand_volume_change", "CO_YMTC"), 2023)],
        "polishing": [_line(f"{b}", polishing[b], 10**6, years=YEARS) for b in ("YMTC", "Hua Hong")],
        "wafers": [_line(f"{b}", wafers[b], 10**6, years=YEARS) for b in ("YMTC", "SMIC")],
        "chain": [_line("Purchases", bought, 10**6, years=YEARS)],
        "node": [_line("Hua Hong", get("node_revenue_share_65nm", "CO_HUAHONG"), years=YEARS),
                 _exact("Nexchip", {y: r | {"value": r["value"] + (n["value"] if (
                     n := get("node_revenue_share_40nm", "CO_NEXCHIP").get(y)) else 0)}
                     for y, r in get("node_revenue_share_65nm", "CO_NEXCHIP").items()})],
        "patents": [_line(NAMES[c], get("invention_patents", c), years=YEARS)
                    for c in ("CO_SMIC", "CO_HUAHONG", "CO_NEXCHIP")],
        "research": [_ratio(NAMES[c], rows, revenue[c], lambda spent, total: spent / total * 100)
                     for c, rows in research.items()],
    }
    for key, group in lines.items():
        for line in group:
            if all(v is None for v in line["values"]):
                raise ValueError(f"{key}, {line['name']}: no verified figure")
    charts = {}
    for key, (kind, title, unit, places, first, shocks) in CHARTS.items():
        charts[key] = _chart(kind, title, lines[key], unit, places) | {"shocks": shocks}
        if first > FIRST:
            charts[key]["first"] = first
    charts["index"]["labels"] = [
        {"labelYear": 2021, "labelShift": 28, "labelAnchor": "start"},
        {"labelYear": 2024, "labelShift": -16, "labelAnchor": "end"}]
    for key in ("legacy_revenue", "legacy_profit"):
        charts[key]["breaks"] = {"Hua Hong": BASE}

    # Purchases of the three groups from three Chinese toolmakers, for the two years that all print.
    orders = [{"name": buyer, "years": [{"name": str(y), "value": float(sum(
        t[buyer][y]["value"] for t in tools.values())) / 1e6} for y in (2019, 2020)]} for buyer in GROUPS]
    sources = [{"name": n, "url": read_url(tools[c])} for c, n in TOOLMAKERS.items()]
    market = {k: read.series(f"{k}_market_size", entity="WLD")[LAST] for k in ("dram", "nand")}
    output = {"dram": sum(get(f"{k}_revenue", "CO_CXMT")[LAST]["value"] for k in ("ddr", "lpddr")),
              "nand": get("nand_revenue", "CO_YMTC")[LAST]["value"]}
    share = [{"name": label, "url": market[k]["source_url"], "value": float(
        output[k] / rate[LAST]["value"] / market[k]["value"] * 100)}
        for k, label in (("dram", "CXMT in DRAM"), ("nand", "YMTC in NAND flash"))]
    surge = read.rows("variable_id = 'nand_price_change'", [], "CO_YMTC", "2026-Q1")[0]
    events = {e["record_id"]: e for e in _checked(store, "impact_records", preview, "position")
              if e["kind"] == "measure" and e["entity_id"] in ("CO_SMIC", "CO_YMTC")
              and "Entity List" in e["title_en"]}
    measures = sorted([{"date": e["dated_on"], "name": NAMES[e["entity_id"]], "title": e["title_en"],
                        "summary": e["summary"], "url": e["page_url"]} for e in events.values()],
                      key=lambda e: e["date"])
    tariff = next(e for e in _checked(store, "policy_events", preview, "event_date")
                  if e["event_id"] == TARIFF)
    at = {k: {line["name"]: dict(zip(YEARS, line["values"], strict=True)) for line in group}
          for k, group in lines.items()}
    return {
        "preview": preview, "all_years": YEARS, "first": FIRST, "final": LAST, "base": BASE,
        "lines": lines, "charts": charts, "at": at, "evidence": of_kind, "measures": measures, "tariff": tariff,
        "firms": _firms(read, revenue, profit), "orders": orders, "order_sources": sources,
        "orders_top": max(y["value"] for o in orders for y in o["years"]), "share": share,
        "tenders": [{"name": str(y), "value": float(r["value"]), "url": r["source_url"]}
                    for y, r in read.series("tender_share", entity="CO_HWATSING").items()],
        "surge": float(surge["value"]), "legacy": list(LEGACY.values()),
        "legacy_profits": {y: sum(at["legacy_profit"][n][y] for n in LEGACY.values())
                           for y in range(BASE, LAST + 1)},
        "downloads": _downloads(evidence), "used": list(read.used.values()),
    }


def read_url(sold: dict[str, dict[int, dict]]) -> str:
    """The prospectus behind a toolmaker's figures for 2019."""
    return next(rows[2019]["source_url"] for rows in sold.values() if 2019 in rows)


def _downloads(evidence: list[dict]) -> dict[str, list[dict]]:
    columns = ("record_id", "kind", "segment", "company", "period", "title_en", "summary",
               "quote_original", "document_title", "page_url", "locator", "checked_by", "check_note")
    return {"legacy-memory-evidence": [{c: r[c] for c in columns} for r in evidence]}


# kind, title for screen readers, unit in the tooltip, decimals, first year, years of a control measure
CHARTS = {
    "index": ("line", "Combined revenue of legacy and memory chip makers", " billion", 1, 2020, []),
    "legacy_revenue": ("line", "Revenue of five legacy chip makers", " billion", 1, 2018, []),
    "memory_revenue": ("line", "Revenue of CXMT and YMTC", " billion", 1, 2022, []),
    "design_revenue": ("line", "Revenue of four memory designers", " billion", 2, 2018, []),
    "legacy_profit": ("line", "Net profit of five legacy chip makers", " billion", 2, 2018, [2020, 2022]),
    "memory_profit": ("line", "Net profit of CXMT and YMTC", " billion", 1, 2022, [2022]),
    "design_profit": ("line", "Net profit of four memory designers", " billion", 2, 2018, [2022]),
    "sold": ("line", "Wafers sold by Hua Hong and SMIC", " million", 2, 2018, []),
    "price": ("line", "Average price of a wafer at Hua Hong and SMIC", " yuan", 0, 2018, []),
    "ddr": ("line", "CXMT, DDR memory: price and volume", "", 0, 2022, []),
    "lpddr": ("line", "CXMT, LPDDR memory: price and volume", "", 0, 2022, []),
    "nand": ("line", "YMTC, NAND flash: price and volume", "", 0, 2023, []),
    "polishing": ("line", "Sales of Hwatsing polishing machines to YMTC and Hua Hong", " million", 0, 2019, [2022]),
    "wafers": ("line", "Sales of NSIG silicon wafers to YMTC and SMIC", " million", 0, 2018, [2020, 2022]),
    "chain": ("bar", "GigaDevice’s purchases from CXMT", " million", 0, 2020, []),
    "node": ("line", "Share of revenue from the newest legacy processes", "%", 1, 2020, []),
    "patents": ("line", "Invention patents held", "", 0, 2020, []),
    "research": ("line", "Research spending as a share of revenue", "%", 1, 2020, []),
}
