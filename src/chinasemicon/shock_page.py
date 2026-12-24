"""Collect the figures for the Post-Shock Period page (2018–2026) from verified records.

The page compares companies before and after US controls reached them, one segment at a time.
A change after a measure is not proof that the measure caused it, so nothing here calculates an
"effect": the page shows levels, ratios and what the companies themselves state.
"""

from collections.abc import Callable

from .policy_page import _checked
from .site import _chart, _line, _Reader
from .store import Store

FIRST, LAST = 2018, 2025
BASE = 2020  # First year with figures for every company compared
SCALED = 2019  # Before this year some companies were too small for a meaningful ratio of stock or research
YEARS = list(range(FIRST, LAST + 1))
CUMULATIVE = "2026-9M"
SEGMENTS = {"foundry": "Foundries", "memory": "Memory", "processors": "Processor design",
            "design": "Other chip design", "eda": "Design software", "equipment": "Equipment",
            "materials": "Materials", "packaging": "Packaging and testing"}
COMPANIES = {  # in the order of the page: name and segment
    "CO_SMIC": ("SMIC", "foundry"), "CO_HUAHONG": ("Hua Hong", "foundry"),
    "CO_NEXCHIP": ("Nexchip", "foundry"),
    "CO_YMTC": ("YMTC", "memory"), "CO_CXMT": ("CXMT", "memory"),
    "CO_CAMBRICON": ("Cambricon", "processors"), "CO_HYGON": ("Hygon", "processors"),
    "CO_LOONGSON": ("Loongson", "processors"), "CO_JINGJIA": ("Jingjia Micro", "processors"),
    "CO_OMNIVISION": ("OmniVision", "design"), "CO_GIGADEVICE": ("GigaDevice", "design"),
    "CO_MONTAGE": ("Montage", "design"),
    "CO_EMPYREAN": ("Empyrean", "eda"),
    "CO_NAURA": ("NAURA", "equipment"), "CO_AMEC": ("AMEC", "equipment"),
    "CO_ACMR_SH": ("ACM Shanghai", "equipment"), "CO_PIOTECH": ("Piotech", "equipment"),
    "CO_HWATSING": ("Hwatsing", "equipment"),
    "CO_NSIG": ("NSIG", "materials"), "CO_ANJI": ("Anji", "materials"),
    "CO_NATA": ("Nata", "materials"),
    "CO_JCET": ("JCET", "packaging"), "CO_TFME": ("Tongfu", "packaging"),
    "CO_HUATIAN": ("Huatian", "packaging"),
}
MEASURES = {"revenue": "revenue", "cost": "operating_cost", "profit": "net_profit_parent",
            "research": "rnd_expenditure", "capex": "capital_expenditure",
            "stock": "inventories", "abroad": "overseas_revenue"}
SUPPLIERS = {"USA": "United States", "JPN": "Japan", "NLD": "Netherlands", "SGP": "Singapore",
             "KOR": "South Korea"}
FOREIGN = {"CO_AMAT": "Applied Materials", "CO_LAM": "Lam Research", "CO_KLA": "KLA"}
# Records of what happened, in the groups shown beside each segment.
DIRECTIONS = {"harm": "Pressure or risk reported", "gain": "Gain reported",
              "adaptation": "How firms adapted", "no_effect": "No major effect reported",
              "other_cause": "Other cause named by the firm"}
TRACKS = {"us_measure": "United States", "allied_control": "Netherlands or Japan"}


def _ratio(name: str, top: dict[int, dict], bottom: dict[int, dict],
           formula: Callable[[float, float], float], since: int = FIRST) -> dict:
    """A figure calculated from two others of the same year. It links to the first one's source."""
    rows = {y: r | {"value": formula(float(r["value"]), float(bottom[y]["value"]))}
            for y, r in top.items() if y in bottom and y >= since}
    return _exact(name, rows)


def _exact(name: str, rows: dict[int, dict]) -> dict:
    return {"name": name, "values": [float(rows[y]["value"]) if y in rows else None for y in YEARS],
            "links": [{"url": rows[y]["source_url"], "published": rows[y]["publication_date"]}
                      if y in rows else None for y in YEARS]}


def _sum(figures: dict[str, dict], codes: list[str], measure: str, year: int) -> float | None:
    """The total of several companies, or None if one of them has no figure."""
    rows = [figures[c][measure].get(year) for c in codes]
    return None if None in rows else float(sum(r["value"] for r in rows))


def _group(figures: dict[str, dict], codes: list[str]) -> dict:
    """Totals of a group of companies in the years for which every one has a figure."""
    years = {}
    for y in YEARS:
        revenue, cost, profit = (_sum(figures, codes, k, y) for k in ("revenue", "cost", "profit"))
        if revenue is None or cost is None or profit is None:
            continue
        years[y] = {"revenue": revenue / 1e9, "profit": profit / 1e9,
                    "margin": (1 - cost / revenue) * 100}
    return {"members": [COMPANIES[c][0] for c in codes], "years": years}


def _index(name: str, group: dict) -> dict:
    base = group["years"][BASE]["revenue"]
    return {"name": name, "links": [None] * len(YEARS), "values": [
        group["years"][y]["revenue"] / base * 100 if y in group["years"] and y >= BASE else None
        for y in YEARS]}


def _nine_months(read: _Reader) -> list[dict]:
    """Revenue and profit of the first nine months of 2026 beside the same months of 2025."""
    found = []
    for code, (name, segment) in COMPANIES.items():
        row = {"code": code, "name": name, "segment": SEGMENTS[segment]}
        for key in ("revenue", "profit"):
            periods = {r["period"]: r for r in read.rows(
                "variable_id = ?", [MEASURES[key]], code, r"202[56]-9M")}
            if CUMULATIVE not in periods:
                break
            row[key] = float(periods[CUMULATIVE]["value"]) / 1e9
            row[f"{key}_before"] = float(periods["2025-9M"]["value"]) / 1e9
            row["url"] = periods[CUMULATIVE]["source_url"]
        else:
            row["growth"] = (row["revenue"] / row["revenue_before"] - 1) * 100
            found.append(row)
    return found


def _records(store: Store, preview: bool) -> list[dict]:
    records = _checked(store, "impact_records", preview, "position")
    for r in records:
        r["company"] = COMPANIES[r["entity_id"]][0] if r["entity_id"] in COMPANIES else ""
        r["segment_name"] = SEGMENTS.get(r["segment"], "Industry")
        r["language"] = "en" if r["kind"] == "measure" else "zh"
    return records


def collect(store: Store, preview: bool = False) -> dict:
    """Everything the page shows, with the observations behind it."""
    read = _Reader(store, preview)
    figures = {code: {key: read.series(variable, entity=code) for key, variable in MEASURES.items()}
               for code in COMPANIES}
    members = {s: [c for c, (_, segment) in COMPANIES.items() if segment == s] for s in SEGMENTS}
    records = _records(store, preview)
    measures = [r for r in records if r["kind"] == "measure"]
    if not measures:
        raise ValueError("Post-Shock Period: no checked record of a measure")
    listed = [c for c in COMPANIES
              if any(r["entity_id"] == c and "Entity List" in r["title_en"] for r in measures)]

    def money(segment: str, key: str, scale: int = 10**9) -> list[dict]:
        return [_line(COMPANIES[c][0], figures[c][key], scale, years=YEARS) for c in members[segment]]

    def margin(segment: str) -> list[dict]:
        return [_ratio(COMPANIES[c][0], figures[c]["revenue"], figures[c]["cost"],
                       lambda revenue, cost: (1 - cost / revenue) * 100) for c in members[segment]]

    def months(segment: str) -> list[dict]:
        return [_ratio(COMPANIES[c][0], figures[c]["stock"], figures[c]["cost"],
                       lambda stock, cost: stock / cost * 12, SCALED) for c in members[segment]]

    def abroad(segment: str) -> list[dict]:
        return [_ratio(COMPANIES[c][0], figures[c]["abroad"], figures[c]["revenue"],
                       lambda part, revenue: part / revenue * 100) for c in members[segment]]

    def effort(segment: str) -> list[dict]:
        return [_ratio(COMPANIES[c][0], figures[c]["research"], figures[c]["revenue"],
                       lambda research, revenue: research / revenue * 100, SCALED)
                for c in members[segment]]

    def customers(code: str, america: str) -> list[dict]:
        return [_exact(name, read.series("customer_region_share", partner=partner, entity=code))
                for partner, name in (("CHN", "China"), ("USA", america))]

    compared = [c for c in COMPANIES if COMPANIES[c][1] != "memory"]  # memory starts in 2022 or 2023
    named = _group(figures, [c for c in compared if c in listed])
    others = _group(figures, [c for c in compared if c not in listed])
    groups = {s: _group(figures, members[s]) for s in SEGMENTS}

    machines = read.series("trade_import_value", "848620", "WLD")
    chips = {flow: read.series(f"trade_{flow}_value", "8542", "WLD") for flow in ("import", "export")}
    processors = read.series("trade_import_value", "854231", "WLD")
    american = {name: read.series("trade_export_value", code, "CHN", "USA")
                for code, name in (("8486", "Chipmaking machines and parts"), ("8542", "Chips"))}

    # Nvidia's fiscal year ends in January, so it is placed in the calendar year that holds most of it.
    nvidia = {name: {y - 1: r for y, r in read.series(variable, entity="CO_NVIDIA").items()}
              for variable, name in (("revenue_from_china_usd", "By billing address"),
                                     ("revenue_from_china_hq_usd", "By head office"))}
    huawei = {key: read.series(MEASURES[key], entity="CO_HUAWEI") for key in ("revenue", "research")}

    lines = {
        "index": [_index("Named by the United States", named), _index("No listing found", others)],
        "foundry_revenue": money("foundry", "revenue"), "foundry_margin": margin("foundry"),
        "smic_customers": customers("CO_SMIC", "United States"),
        "huahong_customers": customers("CO_HUAHONG", "North America"),
        "foundry_capacity": [_line(COMPANIES[c][0], read.series("wafer_capacity", entity=c), 1000,
                                   years=YEARS) for c in members["foundry"][:2]],
        "node": [_line("SMIC", read.series("node_revenue_share_28nm", entity="CO_SMIC"), years=YEARS)],
        "foundry_use": [_line(COMPANIES[c][0], read.series("capacity_utilisation", entity=c),
                              years=YEARS) for c in members["foundry"][:2]],
        "foundry_capex": money("foundry", "capex"), "foundry_stock": months("foundry"),
        "processors_revenue": money("processors", "revenue"),
        "processors_profit": money("processors", "profit"),
        "processors_research": money("processors", "research"),
        "processors_stock": months("processors"),
        "huawei": [_line("Huawei", huawei["revenue"], 10**9, years=YEARS)],
        "huawei_research": [_line("Huawei", huawei["research"], 10**9, years=YEARS)],
        "nvidia": [_line(name, rows, 10**9, years=YEARS) for name, rows in nvidia.items()],
        "design_revenue": money("design", "revenue"), "design_margin": margin("design"),
        "design_abroad": abroad("design"), "design_profit": money("design", "profit"),
        "eda_revenue": money("eda", "revenue", 10**6), "eda_profit": money("eda", "profit", 10**6),
        "eda_research": effort("eda"),
        "equipment_revenue": money("equipment", "revenue"),
        "equipment_margin": margin("equipment"), "equipment_research": effort("equipment"),
        "equipment_stock": months("equipment"),
        "origin": [_line(name, read.series("trade_import_value", "848620", code),
                         percent_of=machines, years=YEARS) for code, name in SUPPLIERS.items()],
        "machines": [_line("Machine imports", machines, 10**9, years=YEARS)],
        "foreign": [_line(name, read.series("revenue_from_china_share", entity=code), years=YEARS)
                    for code, name in FOREIGN.items()],
        "materials_revenue": money("materials", "revenue"),
        "materials_margin": margin("materials"), "materials_profit": money("materials", "profit"),
        "materials_research": effort("materials"), "packaging_profit": money("packaging", "profit"),
        "packaging_revenue": money("packaging", "revenue"),
        "packaging_margin": margin("packaging"), "packaging_abroad": abroad("packaging"),
        "american": [_line(name, rows, 10**9, years=YEARS) for name, rows in american.items()],
        "processor_imports": [_line("Processor imports", processors, 10**9, years=YEARS)],
        "chips": [_line("Imports", chips["import"], 10**9, years=YEARS),
                  _line("Exports", chips["export"], 10**9, years=YEARS)],
    }
    for key, group in lines.items():
        for line in group:
            if all(v is None for v in line["values"]):
                raise ValueError(f"{key}, {line['name']}: no verified figure")

    charts = {k: _chart(kind, title, lines[k], unit, places) | {"shocks": shocks}
              for k, (kind, title, unit, places, shocks) in CHARTS.items()}
    charts["index"] |= {"first": BASE, "labels": [
        {"labelYear": 2024, "labelShift": -14},
        {"labelYear": 2023, "labelShift": 26, "labelAnchor": "start"}]}

    # From 2021 SMIC prints "China region", a wider group than before.
    charts["smic_customers"]["breaks"] = {"China": 2021}

    memory = [{"code": c, "name": COMPANIES[c][0], "rows": _memory(figures[c], read, c)}
              for c in members["memory"]]
    unchecked = "" if preview else "AND checked_by IS NOT NULL "
    events = store.query("SELECT * FROM policy_events WHERE track IN ('us_measure', 'allied_control') "
                         f"{unchecked}ORDER BY event_date")
    for e in events:
        e["place"] = TRACKS[e["track"]]
    statements = [r for r in records if r["kind"] == "statement"]
    return {
        "preview": preview, "all_years": YEARS, "first": FIRST, "final": LAST, "base": BASE,
        "segments": SEGMENTS, "groups": groups, "named": named, "others": others,
        "studies": [f for f in _checked(store, "findings", preview, "position")
                    if f["topic"].startswith("controls")],
        "measures": measures, "statements": statements, "events": events,
        "effects": {s: [{"name": label, "key": key, "rows": [
            r for r in statements if r["segment"] == s and r["direction"] == key]}
            for key, label in DIRECTIONS.items()
            if any(r["segment"] == s and r["direction"] == key for r in statements)]
            for s in SEGMENTS},
        "unlisted": [COMPANIES[c][0] for c in COMPANIES if c not in listed],
        "localisation": [{"name": str(y), "value": float(r["value"]), "url": r["source_url"]}
                         for y, r in read.series("equipment_localisation").items()],
        "memory": memory, "memory_years": [2023, 2024, 2025],
        "nine_months": _nine_months(read), "lines": lines, "charts": charts,
        "at": {k: {line["name"]: dict(zip(YEARS, line["values"], strict=True)) for line in group}
               for k, group in lines.items()},
        "counts": {k: sum(1 for r in statements if r["direction"] == k) for k in DIRECTIONS},
        "downloads": _downloads(records), "used": list(read.used.values()),
    }


def _memory(figures: dict[str, dict], read: _Reader, code: str) -> list[dict]:
    """The rows of the table on the two memory makers, for the years of their prospectuses."""
    use = read.series("capacity_utilisation", entity=code)
    revenue = figures["revenue"]
    return [
        {"name": "Revenue, RMB billion", "line": _line("", revenue, 10**9, years=YEARS)},
        {"name": "Gross margin, per cent", "line": _ratio(
            "", revenue, figures["cost"], lambda a, b: (1 - b / a) * 100)},
        {"name": "Net profit or loss, RMB billion",
         "line": _line("", figures["profit"], 10**9, years=YEARS)},
        {"name": "Research spending, RMB billion",
         "line": _line("", figures["research"], 10**9, years=YEARS)},
        {"name": "Capital expenditure, RMB billion",
         "line": _line("", figures["capex"], 10**9, years=YEARS)},
        {"name": "Capacity in use, per cent", "line": _line("", use, years=YEARS)},
        {"name": "NAND sales outside the mainland, per cent" if code == "CO_YMTC"
         else "Revenue from outside the mainland, per cent",
         "line": _line("", read.series("overseas_revenue_share", entity=code), years=YEARS)},
    ]


def _downloads(records: list[dict]) -> dict[str, list[dict]]:
    columns = ("record_id", "segment", "company", "dated_on", "kind", "direction", "title_en",
               "summary", "quote_original", "document_title", "page_url", "locator", "checked_by",
               "check_note")
    return {"control-impact-records": [{c: r[c] for c in columns} for r in records]}


# kind, title for screen readers, unit in the tooltip, decimals, years marked with a dashed line
CHARTS = {
    "index": ("line", "Index of combined revenue of two groups of chip companies", "", 0, []),
    "foundry_revenue": ("line", "Revenue of three foundries", " billion", 1, [2020, 2022]),
    "foundry_margin": ("line", "Gross margin of three foundries", "%", 1, [2020, 2022]),
    "smic_customers": ("line", "SMIC’s revenue by region of customer", "%", 1, [2020, 2022]),
    "huahong_customers": ("line", "Hua Hong’s revenue by region of customer", "%", 1, [2020, 2022]),
    "foundry_capacity": ("line", "Wafer capacity of SMIC and Hua Hong", " thousand", 0, [2020, 2022]),
    "foundry_use": ("line", "Capacity in use at SMIC and Hua Hong", "%", 1, [2020, 2022]),
    "foundry_capex": ("line", "Capital expenditure of three foundries", " billion", 1, [2020, 2022]),
    "foundry_stock": ("line", "Stock of three foundries in months of cost", " months", 1, [2020, 2022]),
    "processors_revenue": ("line", "Revenue of four designers of processors", " billion", 2, [2019, 2022]),
    "processors_profit": ("line", "Net profit of four designers of processors", " billion", 2, [2019, 2022]),
    "processors_research": ("line", "Research spending of four designers of processors", " billion", 2, [2019, 2022]),
    "processors_stock": ("line", "Stock of four designers of processors in months of cost", " months", 1, [2019, 2022]),
    "huawei": ("line", "Revenue of the Huawei group", " billion", 0, [2019, 2020]),
    "nvidia": ("line", "Nvidia’s revenue from China", " billion", 1, [2022, 2023, 2025]),
    "design_revenue": ("line", "Revenue of three other chip designers", " billion", 1, [2022]),
    "design_margin": ("line", "Gross margin of three other chip designers", "%", 1, [2022]),
    "design_abroad": ("line", "Share of revenue from outside the mainland", "%", 1, [2022]),
    "design_profit": ("line", "Net profit of three other chip designers", " billion", 2, [2022]),
    "eda_revenue": ("bar", "Revenue of Empyrean", " million", 0, []),
    "eda_profit": ("bar", "Net profit of Empyrean", " million", 0, []),
    "eda_research": ("line", "Research spending of Empyrean as a share of revenue", "%", 1, [2024]),
    "equipment_revenue": ("line", "Revenue of five equipment makers", " billion", 1, [2022, 2024]),
    "equipment_margin": ("line", "Gross margin of five equipment makers", "%", 1, [2022, 2024]),
    "equipment_research": ("line", "Research spending of five equipment makers as a share of revenue", "%", 1, [2022, 2024]),
    "equipment_stock": ("line", "Stock of five equipment makers in months of cost", " months", 1, [2022, 2024]),
    "origin": ("line", "Share of chipmaking machine imports by origin", "%", 1, [2022, 2023]),
    "machines": ("bar", "China’s imports of chipmaking machines", " billion", 1, []),
    "foreign": ("line", "China’s share of sales of three American equipment makers", "%", 1, [2022, 2024]),
    "materials_revenue": ("line", "Revenue of three materials makers", " billion", 2, [2022, 2024]),
    "materials_margin": ("line", "Gross margin of three materials makers", "%", 1, [2022, 2024]),
    "materials_profit": ("line", "Net profit of three materials makers", " billion", 2, [2022, 2024]),
    "materials_research": ("line", "Research spending of three materials makers as a share of revenue", "%", 1, [2022, 2024]),
    "packaging_revenue": ("line", "Revenue of three packaging companies", " billion", 1, [2022]),
    "packaging_margin": ("line", "Gross margin of three packaging companies", "%", 1, [2022]),
    "packaging_abroad": ("line", "Share of revenue from outside the mainland", "%", 1, [2022]),
    "packaging_profit": ("line", "Net profit of three packaging companies", " billion", 2, [2022]),
    "american": ("line", "Exports of the United States to China", " billion", 1, [2020, 2022]),
    "processor_imports": ("bar", "China’s imports of processors and controllers", " billion", 1, []),
    "chips": ("line", "China’s imports and exports of integrated circuits", " billion", 0, [2020, 2022]),
}
