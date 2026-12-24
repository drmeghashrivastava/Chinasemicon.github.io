"""Collect the figures for the Case Studies page: SMIC and YMTC, 2014–2026, from verified records.

Both firms are read through the same questions. YMTC has published accounts only from 2023, so
nothing is calculated for it before that year, and quarterly figures exist for SMIC only.
"""

from datetime import date
from decimal import Decimal

from .policy_page import _investments, _Yuan
from .site import _chart, _line, _Reader
from .store import Store

FIRST, LAST = 2014, 2025
YEARS = list(range(FIRST, LAST + 1))
FIRMS = {"CO_SMIC": "SMIC", "CO_YMTC": "YMTC"}
SINCE = 2023  # first year of YMTC's accounts
RESTATED = 2021  # SMIC's grants follow the official definition of 2023 from this year
QUARTERS = [f"{y}-Q{q}" for y in range(2014, 2027) for q in range(1, 5)][:51]
# Measures drawn in the quarterly charts. Quarter n reaches from n - 0.5 to n + 0.5.
LISTED = {"at": 27.36, "name": "Listed"}  # 18 December 2020
RULES = {"at": 34.57, "name": "Controls"}  # 7 October 2022
HUAWEI = {"at": 26.33, "name": "Huawei rule"}  # chips for Huawei stopped in mid-September 2020
BILLION, MILLION = 10**9, 10**6
SUPPLIERS = [  # Chinese suppliers that print what they sold to one of the two firms
    ("CO_AMEC", "AMEC", "Etching machines"), ("CO_ACMR_SH", "ACM Shanghai", "Cleaning machines"),
    ("CO_PIOTECH", "Piotech", "Thin-film machines"), ("CO_HWATSING", "Hwatsing", "Polishing machines"),
    ("CO_ANJI", "Anji", "Polishing liquids"), ("CO_NSIG", "NSIG", "Silicon wafers")]
BUYERS = {"SMIC": ("CO_SMIC", ("CO_SMIC_SH", "CO_SMIC_BJ", "CO_SMIC_SZ", "CO_SMIC_NORTH",
                               "CO_SMIC_SOUTH", "CO_SMIC_JC")),
          "YMTC": ("CO_YMTC", ("CO_YMTC_TECH", "CO_XMC"))}
SALE_YEARS = list(range(2016, 2024))
HOLDERS = {"INV_CICT": "China Information and Communication Technology Group",
           "FUND_ICF1": "Big Fund I", "FUND_ICF2": "Big Fund II",
           "INV_HB_CS": "Hubei Changsheng", "INV_XINFEI": "Xinfei Technology (formerly of Tsinghua Unigroup)",
           "INV_HB_KT": "Hubei Science and Technology Investment",
           "INV_GG_CT": "Guanggu Changcun", "INV_GUOXIN": "Guoxin Fund",
           "INV_CJ": "Changjiang Industry Group"}
KINDS = ("rule", "response", "technology", "supplier", "facility", "cause", "support")
BOTH = KINDS[:-1]  # support is shown with the money, which both firms have
GRADES = {"official": "Official document", "company": "Company statement",
          "partner": "Supplier’s statement", "independent": "Outside report"}
# The table of both firms by year: variable, label, unit, scale, decimals.
DASHBOARD = [
    ("Finance", [("revenue", "Revenue", "RMB billion", BILLION, 1),
                 ("net_profit_parent", "Net profit", "RMB billion", BILLION, 1),
                 ("gross_margin", "Gross margin", "%", 1, 1),
                 ("capital_expenditure", "Investment in plants and equipment", "RMB billion", BILLION, 1),
                 ("total_assets", "Total assets", "RMB billion", BILLION, 0),
                 ("inventories", "Stocks", "RMB billion", BILLION, 1)]),
    ("Research", [("rnd_expenditure", "Research spending", "RMB billion", BILLION, 2),
                  ("rnd_staff", "Research staff", "people", 1, 0)]),
    ("Production", [("capacity_utilisation", "Use of capacity", "%", 1, 1),
                    ("wafer_capacity", "Monthly capacity", "8-inch wafers", 1, 0),
                    ("wafers_sold", "Wafers sold", "million, 8-inch", MILLION, 2),
                    ("electricity_use", "Electricity used", "billion kWh", BILLION, 2)]),
    ("Market and supply", [
        ("material_supplier_top5_share", "Five largest suppliers of materials", "% of purchases", 1, 1),
        ("customer_region_share", "Customers in China, by revenue", "%", 1, 1),
        ("nand_price_change", "Change in the price of NAND flash", "%", 1, 1),
        ("nand_volume_change", "Change in the volume of NAND flash", "%", 1, 1)])]


def _quarterly(read: _Reader, name: str, variable: str, scale: int = 1, partner: str | None = None) -> dict:
    """One figure of SMIC for every quarter, with the release it comes from."""
    rows = {r["period"]: r for r in read.rows(
        "variable_id = ? AND counterparty_id IS NOT DISTINCT FROM ?", [variable, partner],
        "CO_SMIC", r"\d{4}-Q[1-4]")}
    found = [rows.get(p) for p in QUARTERS]
    return {"name": name, "values": [float(r["value"]) / scale if r else None for r in found],
            "links": [{"url": r["source_url"], "published": r["publication_date"]} if r else None
                      for r in found]}


def _sales(read: _Reader) -> list[dict]:
    """What each Chinese supplier sold to each firm, in million yuan by year.

    A supplier prints either a total for the group or the companies of it. Years without a printed
    figure stay empty, because a customer outside the largest five is not named.
    """
    result = []
    for code, name, product in SUPPLIERS:
        rows = read.rows("variable_id = 'sales_to_customer'", [], code)
        for buyer, (group, parts) in BUYERS.items():
            years = {}
            for year in SALE_YEARS:
                found = [r for r in rows if r["reporting_year"] == year]
                chosen = ([r for r in found if r["counterparty_id"] == group]
                          or [r for r in found if r["counterparty_id"] in parts])
                if chosen:
                    years[year] = {"value": float(sum((r["value"] for r in chosen), Decimal(0))) / MILLION,
                                   "url": chosen[0]["source_url"]}
            if years:
                result.append({"supplier": name, "product": product, "buyer": buyer, "years": years})
    return result


def _owners(read: _Reader, code: str) -> list[dict]:
    """Shares held by the named state investors, one group of bars for each date."""
    rows = read.rows("variable_id = 'shareholding'", [], code)
    result = []
    for year in sorted({r["reporting_year"] for r in rows}):
        held = [{"name": HOLDERS[r["counterparty_id"]], "value": float(r["value"])}
                for r in rows if r["reporting_year"] == year and r["counterparty_id"] in HOLDERS]
        result.append({"year": year, "holders": sorted(held, key=lambda h: -h["value"]),
                       "total": sum(h["value"] for h in held),
                       "url": next(r["source_url"] for r in rows if r["reporting_year"] == year)})
    return result


def _dashboard(read: _Reader) -> list[dict]:
    """One row for each year and indicator. An indicator neither firm has in a year is left out."""
    result = []
    for group, indicators in DASHBOARD:
        for variable, label, unit, scale, places in indicators:
            partner = "CHN" if variable == "customer_region_share" else None
            found = {c: read.series(variable, partner=partner, entity=c) for c in FIRMS}
            for year in YEARS:
                cells = {FIRMS[c]: {"value": float(rows[year]["value"]) / scale,
                                    "url": rows[year]["source_url"]} if year in rows else None
                         for c, rows in found.items()}
                if any(cells.values()):
                    result.append({"group": group, "label": label, "unit": unit, "places": places,
                                   "year": year, "cells": cells})
    return result


def collect(store: Store, preview: bool = False) -> dict:
    """Everything the page shows, with the observations behind it."""
    read = _Reader(store, preview)

    def get(variable: str, code: str) -> dict[int, dict]:
        return {y: r for y, r in read.series(variable, entity=code).items() if FIRST <= y <= LAST}

    def line(variable: str, code: str, scale: int = 1, name: str = "") -> dict:
        return _line(name or FIRMS[code], get(variable, code), scale, years=YEARS)

    def both(variable: str, scale: int = 1) -> list[dict]:
        return [line(variable, c, scale) for c in FIRMS]

    def quarter(variable: str, name: str, scale: int = 1, partner: str | None = None) -> list[dict]:
        return [_quarterly(read, name, variable, scale, partner)]

    records = store.query(
        "SELECT t.*, d.source_url, d.title_original AS document_title, d.publication_date, "
        "s.name_en AS publisher FROM case_records t JOIN documents d USING (document_id) "
        f"JOIN sources s USING (source_id) {'' if preview else 'WHERE t.checked_by IS NOT NULL'} "
        "ORDER BY position")
    for r in records:
        r["firm"], r["grade_name"] = FIRMS[r["entity_id"]], GRADES[r["grade"]]
        r["year"], r["dated"] = r["dated_on"][:4], _dated(r["dated_on"])
        # The rules were read through the API of the Federal Register, which has no page numbers.
        r["place"] = r["locator"].replace("passage returned by the Federal Register API",
                                          "US Federal Register")
        r["language"] = "zh" if any("一" <= c <= "鿿" for c in r["quote_original"]) else "en"
    of_kind = {k: sorted((r for r in records if r["kind"] == k), key=lambda r: r["dated_on"])
               for k in KINDS}
    if missing := [k for k in BOTH if {r["firm"] for r in of_kind[k]} != set(FIRMS.values())]:
        raise ValueError(f"Case Studies: no checked record for both firms of {missing}")

    revenue, research = ({c: get(v, c) for c in FIRMS} for v in ("revenue", "rnd_expenditure"))
    lines = {
        "index": both("revenue", BILLION),
        "early": [line("revenue_usd", "CO_SMIC", BILLION, "Revenue"),
                  line("capital_expenditure_usd", "CO_SMIC", BILLION, "Investment")],
        "profit": both("net_profit_parent", BILLION),
        "capex": both("capital_expenditure", BILLION),
        "research": both("rnd_expenditure", BILLION),
        "intensity": [_line(FIRMS[c], {y: r for y, r in research[c].items() if y in revenue[c]},
                            percent_of=revenue[c], years=YEARS) for c in FIRMS],
        "staff": both("rnd_staff"),
        "top5": both("material_supplier_top5_share"),
        "grants": [line("government_subsidy", "CO_SMIC", BILLION)],
        "nand_peers": [line("gross_margin", c, 1, n) for c, n in (
            ("CO_YMTC", "YMTC"), ("CO_SKHYNIX", "SK hynix"), ("CO_MICRON", "Micron"),
            ("CO_KIOXIA", "Kioxia"))],
        "foundry_peers": [line("gross_margin", c, 1, n) for c, n in (
            ("CO_SMIC", "SMIC"), ("CO_HUAHONG", "Hua Hong"), ("CO_TSMC", "TSMC"))],
        "q_node": quarter("node_revenue_share_28nm", "28 nm and below"),
        "q_margin": quarter("gross_margin", "Gross margin"),
        "q_use": quarter("capacity_utilisation", "Use of capacity"),
        "q_capacity": quarter("wafer_capacity", "Capacity", 1000),
        "q_revenue": quarter("revenue_usd", "Revenue", BILLION),
        "q_america": quarter("customer_region_share", "North America", partner="USA"),
    }
    for key, group in lines.items():
        for one in group:
            if all(v is None for v in one["values"]):
                raise ValueError(f"{key}, {one['name']}: no verified figure")
    charts = {}
    for key, (kind, title, unit, places, first, last, marks) in CHARTS.items():
        chart = _chart(kind, title, lines[key], unit, places)
        if key.startswith("q_"):
            chart |= {"periods": QUARTERS, "marks": marks}
            if key == "q_node":  # drawn only for the quarters in which SMIC printed it
                a, b = QUARTERS.index("2015-Q3"), QUARTERS.index("2021-Q4") + 1
                chart["periods"] = QUARTERS[a:b]
                chart["series"] = [c | {"values": c["values"][a:b]} for c in chart["series"]]
                chart["marks"] = [m | {"at": m["at"] - a} for m in marks]
        elif first > FIRST:
            chart["first"] = first
        if last < LAST:
            chart["last"] = last
        charts[key] = chart
    charts["index"]["labels"] = [{"labelYear": 2021, "labelShift": -14},
                                 {"labelYear": 2025, "labelShift": 26}]

    yuan = _Yuan(read)
    paid = [r for r in _investments(store, preview, yuan) if r["group_id"] in FIRMS and r["paid"]]
    capital = {FIRMS[c]: {} for c in FIRMS}
    for r in paid:
        for year, amount in r["yuan_by_year"].items():
            firm = capital[FIRMS[r["group_id"]]]
            firm[year] = firm.get(year, 0) + float(amount) / BILLION
    at = {k: {one["name"]: dict(zip(QUARTERS if k.startswith("q_") else YEARS, one["values"], strict=True))
              for one in group} for k, group in lines.items()}
    ymtc = {v: {r["period"]: float(r["value"]) for r in read.rows("variable_id = ?", [v], "CO_YMTC", ".*")}
            for v in ("nand_price_change", "nand_volume_change", "nand_unit_cost_change", "revenue",
                      "gross_margin", "net_profit_parent", "registered_capital", "electricity_use",
                      "long_term_loans", "debt_ratio", "inventory_write_down", "capacity_utilisation",
                      "overseas_revenue_share")}
    sales, dashboard = _sales(read), _dashboard(read)
    used = list(read.used.values())
    return {
        "preview": preview, "all_years": YEARS, "first": FIRST, "final": LAST, "since": SINCE,
        "quarters": QUARTERS, "lines": lines, "charts": charts, "at": at, "records": of_kind,
        "timeline": sorted((r for r in records if r["kind"] in ("rule", "response")),
                           key=lambda r: (r["dated_on"], r["position"])),
        "by_id": {r["record_id"]: r for r in records},
        "china_share": {r["year"]: r["cells"]["SMIC"]["value"] for r in dashboard
                        if r["label"] == "Customers in China, by revenue"},
        "sales": sales, "sale_years": SALE_YEARS,
        "sales_top": max(y["value"] for s in sales for y in s["years"].values()),
        "owners": {FIRMS[c]: _owners(read, c) for c in FIRMS}, "capital": capital,
        "training": {v: {y: float(r["value"]) for y, r in get(v, "CO_SMIC").items()}
                     for v in ("rnd_14nm_below", "invention_patents", "wafers_sold", "wafer_price")},
        "ymtc": ymtc, "smic_nine": {
            v: {r["period"]: float(r["value"]) / BILLION for r in read.rows(
                "variable_id = ?", [v], "CO_SMIC", r"202[56]-9M")} for v in ("revenue", "net_profit_parent")},
        "dashboard": dashboard, "downloads": _downloads(records),
        "used": used, "used_by_firm": {
            "smic": [r for r in used if r["entity_id"] == "CO_SMIC"],
            "ymtc": [r for r in used if r["entity_id"] == "CO_YMTC"]},
        "restated": RESTATED, "documents": _documents(used, records),
        "documents_by": {"smic_ipo": next(r["page_url"] for r in records if r["record_id"] == "CS_C01")},
    }


def _dated(text: str) -> str:
    """'2020-12-18' as '18 December 2020', and shorter dates in the same way."""
    parts = [int(p) for p in text.split("-")]
    whole = date(*parts, *[1] * (3 - len(parts)))
    return {1: f"{whole:%Y}", 2: f"{whole:%B %Y}", 3: f"{whole.day} {whole:%B %Y}"}[len(parts)]


def _documents(used: list[dict], records: list[dict]) -> list[dict]:
    """The register of sources: every document behind a figure or a passage, once."""
    found = {}
    for r in used:
        found[r["source_url"]] = {"publisher": r["source_name"], "title": r["document_title"],
                                  "published": r["publication_date"], "url": r["source_url"]}
    for r in records:
        found.setdefault(r["source_url"], {"publisher": r["publisher"], "title": r["document_title"],
                                           "published": r["publication_date"], "url": r["page_url"]})
    return sorted(found.values(), key=lambda d: (d["publisher"], str(d["published"] or ""), d["url"]))


def _downloads(records: list[dict]) -> dict[str, list[dict]]:
    columns = ("record_id", "firm", "kind", "grade", "dated_on", "title_en", "summary",
               "quote_original", "document_title", "page_url", "locator", "checked_by", "check_note")
    return {"case-studies-evidence": [{c: r[c] for c in columns} for r in records]}


# kind, title for screen readers, unit in the tooltip, decimals, first year, last year, measures
CHARTS = {
    "index": ("line", "Revenue of SMIC and YMTC", " billion", 1, 2018, LAST, []),
    "early": ("line", "Revenue and investment of SMIC before its listing", " billion", 2, 2014, 2020, []),
    "profit": ("line", "Net profit of SMIC and YMTC", " billion", 1, 2018, LAST, []),
    "capex": ("line", "Investment of SMIC and YMTC in plants and equipment", " billion", 1, 2018, LAST, []),
    "research": ("line", "Research spending of SMIC and YMTC", " billion", 2, 2018, LAST, []),
    "intensity": ("line", "Research spending as a share of revenue", "%", 1, 2018, LAST, []),
    "staff": ("line", "Research staff of SMIC and YMTC", "", 0, 2017, LAST, []),
    "top5": ("line", "Share of the five largest suppliers of materials", "%", 1, 2017, LAST, []),
    "grants": ("bar", "Government grants received by SMIC", " billion", 2, 2018, LAST, []),
    "nand_peers": ("line", "Gross margin of YMTC and three foreign memory makers", "%", 1, 2023, LAST, []),
    "foundry_peers": ("line", "Gross margin of SMIC, Hua Hong and TSMC", "%", 1, 2023, LAST, []),
    "q_node": ("line", "Share of SMIC’s revenue from its newest processes", "%", 1, 2014, LAST, [HUAWEI]),
    "q_margin": ("line", "Gross margin of SMIC by quarter", "%", 1, 2014, LAST, [LISTED, RULES]),
    "q_use": ("line", "Use of SMIC’s capacity by quarter", "%", 1, 2014, LAST, [LISTED, RULES]),
    "q_capacity": ("line", "Capacity of SMIC by quarter", " thousand", 0, 2014, LAST, [LISTED, RULES]),
    "q_revenue": ("line", "Revenue of SMIC by quarter", " billion", 2, 2014, LAST, [LISTED, RULES]),
    "q_america": ("line", "Share of SMIC’s revenue from North America", "%", 1, 2014, LAST, [LISTED, RULES]),
}
