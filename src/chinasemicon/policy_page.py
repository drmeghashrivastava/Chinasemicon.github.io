"""Collect the figures for the Policy & Progress page (2014–2022) from verified records.

Three things are kept apart throughout: the money the state mobilised, the growth of the
industry, and the technology it gained. Amounts in several currencies are converted to yuan
here, for this page only, at the World Bank's average rate for the year of payment.
"""

import re
from decimal import Decimal

from .site import _chart, _latest, _line, _Reader
from .store import Store
from .units import convert, paid_by_year, parse_number

FIRST, LAST = 2014, 2022
YEARS = list(range(FIRST, LAST + 1))
SEGMENTS = {"foundry": "Foundry", "memory": "Memory", "equipment": "Equipment",
            "materials": "Materials", "packaging": "Packaging and testing",
            "design": "Chip design"}
# Rows of the policy chart. The class is one of the four colours that the site already has.
POLICY_KINDS = {
    "plans": {"name": "National plans and policies", "colour": "china_industrial",
              "categories": ("framework", "five_year_plan")},
    "funds": {"name": "National investment funds", "colour": "us_measure",
              "categories": ("investment_fund",)},
    "tax": {"name": "Tax and duty relief", "colour": "allied_control",
            "categories": ("tax_and_duty",)},
    "local": {"name": "City policies", "colour": "china_control", "categories": ("local_policy",)},
}
STAGES = {"founded": "Founded", "construction": "Construction", "verification": "Customer testing",
          "product_launch": "Product launched", "commercial_production": "Commercial production"}
FORMS = {"capital_contribution": "Capital contribution", "share_subscription": "New shares",
         "convertible_securities": "Convertible debt or securities",
         "share_purchase": "Purchase of existing shares", "share_exchange": "Exchange of shares",
         "disposal": "Sale by the fund"}
NEW_MONEY = ("capital_contribution", "share_subscription", "convertible_securities")
GRADES = {"confirmed": "Documented", "contextual": "Contextual", "not_shown": "Not shown"}
FUNDS = {"FUND_ICF1": "Big Fund I", "FUND_ICF2": "Big Fund II"}
LEVELS = {"FUND_ICF1": "Big Fund I (national)", "FUND_ICF2": "Big Fund II (national)",
          "municipal": "City funds and companies", "provincial": "Provincial funds",
          "state_enterprise": "Other state-owned investors"}
WHOLLY_OWNED = {"INV_XINDONG": "FUND_ICF1"}  # Xunxin belongs to Big Fund I.
COMPANIES = {
    "CO_SMIC": ("SMIC", "foundry"), "CO_HUAHONG": ("Hua Hong Semiconductor", "foundry"),
    "CO_NEXCHIP": ("Nexchip", "foundry"),
    "CO_NAURA": ("NAURA", "equipment"), "CO_AMEC": ("AMEC", "equipment"),
    "CO_ACMR_SH": ("ACM Research (Shanghai)", "equipment"),
    "CO_PIOTECH": ("Piotech", "equipment"), "CO_HWATSING": ("Hwatsing", "equipment"),
    "CO_NSIG": ("National Silicon Industry Group", "materials"),
    "CO_ANJI": ("Anji Microelectronics", "materials"),
    "CO_NATA": ("Nata Opto-electronic", "materials"),
    "CO_JCET": ("JCET", "packaging"), "CO_TFME": ("Tongfu Microelectronics", "packaging"),
    "CO_HUATIAN": ("Huatian Technology", "packaging"),
    "CO_OMNIVISION": ("Will Semiconductor (OmniVision)", "design"),
    "CO_GIGADEVICE": ("GigaDevice", "design"), "CO_MONTAGE": ("Montage Technology", "design"),
}
IN_DOLLARS = {"CO_SMIC", "CO_HUAHONG"}
# What a reader must know before comparing a company's figures over time.
COMPANY_NOTES = {
    "CO_SMIC": "Reports in US dollars. Research spending for 2014 is left out because its "
               "presentation changed. Government funding is the part shown as other operating "
               "income, found from 2017.",
    "CO_HUAHONG": "Reports in US dollars. For 2021 and 2022 capital expenditure is what the company "
                  "calls capital investments. Grants are those shown as other income.",
    "CO_NEXCHIP": "Controlled by the city of Hefei. Figures begin with its prospectus.",
    "CO_NAURA": "Took its present form in a merger in 2016. Earlier figures are those of "
                "Sevenstar Electronics and are not comparable.",
    "CO_AMEC": "Capital expenditure leaves out development costs recorded as an asset, which were "
               "larger than the amounts shown for 2017 to 2019.",
    "CO_PIOTECH": "Big Fund I held shares before the listing, but the price it paid was not found.",
    "CO_NSIG": "Shanghai Xinsheng and Okmetic, of Finland, entered its accounts in July 2016 and "
               "Simgui in March 2019, which explains part of the growth.",
    "CO_NATA": "Research spending for 2019 is as first published; it was later restated.",
    "CO_JCET": "Bought STATS ChipPAC, of Singapore, in 2015. The figures for that year include "
               "five months of it.",
    "CO_TFME": "Bought two AMD plants, in Suzhou and Penang, in 2016. They are included from 29 "
               "April of that year.",
    "CO_HUATIAN": "Bought control of Unisem, of Malaysia, in January 2019. Revenue for 2017 is as "
                  "first published; it was later restated.",
    "CO_OMNIVISION": "Bought OmniVision in August 2019. The figures for 2019 include a full year "
                     "of it, and earlier ones are those of Will Semiconductor alone.",
    "CO_GIGADEVICE": "Big Fund I bought existing shares in 2017, which brought the company no "
                     "money. The company bought Silead, a designer of touch and fingerprint chips, in 2019, "
                     "which is included from June of that year.",
}
MEASURES = {
    "revenue": "Revenue", "net_profit_parent": "Net profit of shareholders",
    "rnd_expenditure": "Research and development", "capital_expenditure": "Capital expenditure",
    "government_subsidy": "Government grants",
}
INDUSTRY = {"CN_IC_DESIGN": "Design", "CN_IC_MFG": "Manufacturing",
            "CN_IC_PACK": "Packaging and testing"}
FOUNDRIES = {"CO_SMIC": "SMIC", "CO_HUAHONG": "Hua Hong"}


def _in_period(rows: dict[int, dict]) -> dict[int, dict]:
    return {y: r for y, r in rows.items() if FIRST <= y <= LAST}


class _Yuan:
    """Converts amounts to yuan at the average rate of a year and remembers nothing else."""

    def __init__(self, read: _Reader):
        self.per_dollar = {e: read.series("exchange_rate_usd", entity=e) for e in ("CHN", "HKG")}
        for economy, rates in self.per_dollar.items():
            if missing := [y for y in YEARS if y not in rates]:
                raise ValueError(f"exchange rate of {economy}: no verified figure for {missing}")

    def __call__(self, amount: Decimal, currency: str, year: int) -> Decimal:
        if currency == "CNY":
            return amount
        dollars = amount / self.per_dollar["HKG"][year]["value"] if currency == "HKD" else amount
        return dollars * self.per_dollar["CHN"][year]["value"]


def _checked(store: Store, table: str, preview: bool, order: str) -> list[dict]:
    """Rows of a table of checked records, each with its document."""
    where = "" if preview else " WHERE t.checked_by IS NOT NULL"
    joined = "" if table == "policy_links" else " JOIN documents d USING (document_id)"
    columns = "" if table == "policy_links" else ", d.source_url, d.title_original AS document_title"
    return store.query(f"SELECT t.*{columns} FROM {table} t{joined}{where} ORDER BY {order}")


def _investments(store: Store, preview: bool, yuan: _Yuan) -> list[dict]:
    investors = {r["entity_id"]: r for r in store.query("SELECT * FROM entities")}
    rows = _checked(store, "investments", preview, "investment_id")
    for r in rows:
        investor = investors[r["investor_id"]]
        owner = WHOLLY_OWNED.get(r["investor_id"], r["investor_id"])
        r["investor"] = FUNDS.get(owner) or investor["name_en"]
        if owner != r["investor_id"]:
            r["investor"] += f", through {investor['name_en']}"
        # Listed companies also appear as investors. Their own money is not counted.
        r["level"] = owner if owner in FUNDS else investor["segment"]
        r["level_name"] = LEVELS.get(r["level"], "Listed company")
        r["segment_name"], r["form_name"] = SEGMENTS[r["segment"]], FORMS[r["form"]]
        r["year"] = int((r["completed_on"] or r["agreed_on"])[:4])
        r["yuan"], amount = None, None
        r["printed"] = f"{r['amount_original']} {r['unit_original']}" if r["amount_original"] else ""
        if r["amount_original"]:
            amount = convert(r["amount_original"], r["unit_original"], r["currency"])
        elif r["shares_original"]:  # The source prints shares and a price but no total.
            amount = (Decimal(r["shares_original"].replace(",", "")) * Decimal(r["price_original"]))
            r["printed"] = f"{r['shares_original']} shares at {r['currency']} {r['price_original']}"
        r["years"] = str(r["year"])
        r["yuan_by_year"] = {}
        if amount is not None:
            # A filing may print the payments of each year for all investors together. Each
            # investor is then given the same division, so the sums by year are as printed.
            printed = {y: parse_number(v)
                       for y, v in paid_by_year(r["paid_by_year"] or f"{r['year']}: 1").items()}
            whole = sum(printed.values())
            r["yuan_by_year"] = {y: yuan(amount * part / whole, r["currency"], y)
                                 for y, part in printed.items()}
            r["yuan"] = sum(r["yuan_by_year"].values())
            if len(printed) > 1:
                r["years"] = f"{min(printed)}–{max(printed)}"
        # Money that is documented as paid, once, to the company or its project.
        r["paid"] = r["counted"]
        r["amounts"] = {y: float(v) / 10**9 for y, v in r["yuan_by_year"].items()} if r["paid"] else {}
        # A promise of new money. Payments made under it have rows of their own.
        r["pledged"] = r["stage"] != "completed" and r["form"] in NEW_MONEY
        r["status"] = "Paid" if r["paid"] else "Commitment" if r["pledged"] else "Not counted"
    return rows


def _sum(rows: list[dict], year: int | None = None, **match) -> float:
    """Billion yuan paid in the rows that match, in one year or in all of them."""
    return float(sum((r["yuan_by_year"].get(year, 0) if year else r["yuan"] for r in rows if r["paid"]
                      and all(r[k] == v for k, v in match.items())), Decimal(0)) / 10**9)


def _left_out(rows: list[dict], *ids: str) -> float:
    """Billion yuan of named transactions that are not counted."""
    found = [r for r in rows if r["investment_id"] in ids and not r["paid"]]
    if len(found) != len(ids):
        raise ValueError(f"{ids}: rewrite the list of gaps, because these are counted or missing")
    return float(sum(r["yuan"] for r in found) / 10**9)


def _paid_under_commitments(rows: list[dict]) -> float:
    """Billion yuan of the payments that the commitments name as made under them."""
    named = {i for r in rows if r["pledged"] for i in re.findall(r"\bI\d{3}\b", r["overlap_note"])}
    return float(sum((r["yuan"] for r in rows if r["paid"] and r["investment_id"] in named),
                     Decimal(0)) / 10**9)


def _ranked(rows: list[dict], key: str, names: dict | None = None) -> list[dict]:
    """Totals paid by one field, largest first."""
    groups = {r[key] for r in rows if r["paid"]}
    found = [{"name": (names or {}).get(g, g) or "Several or not recorded", "key": g,
              "value": _sum(rows, **{key: g}),
              "count": sum(1 for r in rows if r["paid"] and r[key] == g)} for g in groups]
    return sorted(found, key=lambda b: -b["value"])


def _group_name(row: dict) -> str:
    """The company behind a recipient, so that several plants of one company are one bar."""
    known = {**{k: v[0] for k, v in COMPANIES.items()},
             "CO_YMTC": "Yangtze Memory (YMTC)", "CO_CXMT": "CXMT"}
    return known.get(row["group_id"], row["recipient"])


def _companies(read: _Reader, investments: list[dict], milestones: list[dict]) -> list[dict]:
    found = []
    for code, (name, segment) in COMPANIES.items():
        suffix = "_usd" if code in IN_DOLLARS else ""
        series = {m: _in_period(read.series(m + suffix, entity=code)) for m in MEASURES}
        revenue = series["revenue"]
        if LAST not in revenue:
            raise ValueError(f"{code}: no verified revenue for {LAST}")
        first = min(revenue)
        both = [y for y in series["government_subsidy"] if y in revenue]
        found.append({
            "code": code, "name": name, "segment": segment, "segment_name": SEGMENTS[segment],
            "currency": "US$" if suffix else "RMB", "first_year": first, "rows": series,
            "revenue_first": float(revenue[first]["value"] / 10**6),
            "revenue_last": float(revenue[LAST]["value"] / 10**6),
            "growth": float(revenue[LAST]["value"] / revenue[first]["value"]),
            "research_share": float(series["rnd_expenditure"][LAST]["value"]
                                    / revenue[LAST]["value"] * 100),
            "grants_first_year": min(both),
            "grants_share": float(sum(series["government_subsidy"][y]["value"] for y in both)
                                  / sum(revenue[y]["value"] for y in both) * 100),
            "invested": _sum(investments, group_id=code),
            "milestones": [m for m in milestones if m["entity_id"] == code],
            "note": COMPANY_NOTES.get(code, ""),
            "lines": [_line(label, series[m], 10**6, years=YEARS) for m, label in MEASURES.items()],
        })
    return found


def _panel(companies: list[dict], yuan: _Yuan) -> dict:
    """Revenue and grants of the companies that have a figure for every year."""
    def complete(company: dict, measure: str) -> bool:
        return set(YEARS) <= set(company["rows"][measure])

    def total(company: dict, measure: str, year: int) -> Decimal:
        currency = "USD" if company["currency"] == "US$" else "CNY"
        return yuan(company["rows"][measure][year]["value"], currency, year)

    members = [c for c in companies if complete(c, "revenue")]
    grants = [c for c in members if complete(c, "government_subsidy")]

    def series(name: str, group: list[dict], measure: str) -> dict:
        return {"name": name, "links": [{"url": group[0]["rows"][measure][y]["source_url"],
                                         "published": None} for y in YEARS],
                "values": [float(sum(total(c, measure, y) for c in group) / 10**9) for y in YEARS]}

    by_segment = [series(name, group, "revenue") for key, name in SEGMENTS.items()
                  if (group := [c for c in members if c["segment"] == key])]
    whole = series("Revenue", members, "revenue")
    paid = series("Government grants", grants, "government_subsidy")
    base = series("Revenue", grants, "revenue")
    return {"members": [c["name"] for c in members], "grant_members": [c["name"] for c in grants],
            "segments": by_segment, "revenue": whole, "grants": paid,
            "grants_share": [a / b * 100 for a, b in zip(paid["values"], base["values"], strict=True)],
            "outside": [c["name"] for c in companies if c not in members]}


def _funds(read: _Reader, investments: list[dict]) -> list[dict]:
    found = []
    for code, name in FUNDS.items():
        capital = read.series("fund_registered_capital", entity=code)
        assets = read.rows("variable_id = 'fund_total_assets'", [], code, r"\d{4}(-\d{2})?")
        if not capital or not assets:
            raise ValueError(f"{code}: no verified registered capital or total assets")
        year = max(capital)
        found.append({
            "code": code, "name": name, "year": year,
            "capital": float(capital[year]["value"] / 10**9), "capital_url": capital[year]["source_url"],
            "assets": float(assets[-1]["value"] / 10**9), "assets_period": assets[-1]["period"],
            "assets_url": assets[-1]["source_url"],
            "paid": _sum(investments, level=code),
            "payments": sum(1 for r in investments if r["paid"] and r["level"] == code)})
    return found


def _links(store: Store, preview: bool, policies: list[dict]) -> list[dict]:
    titles = {p["policy_id"]: p for p in policies}
    rows = [r for r in _checked(store, "policy_links", preview, "position")
            if r["policy_id"] in titles]
    for r in rows:
        r["policy"] = titles[r["policy_id"]]
        r["funding"], r["result"] = GRADES[r["funding_grade"]], GRADES[r["outcome_grade"]]
    return rows


def collect(store: Store, preview: bool = False) -> dict:
    """Everything the page shows, with the observations behind it."""
    read = _Reader(store, preview)
    yuan = _Yuan(read)

    def series(variable: str, entity: str = "CHN", **options) -> dict[int, dict]:
        return _in_period(read.series(variable, entity=entity, **options))

    policies = _checked(store, "policies", preview, "issued_on")
    for p in policies:
        p["kind"] = next(k for k, v in POLICY_KINDS.items() if p["category"] in v["categories"])
    investments = _investments(store, preview, yuan)
    for r in investments:
        r["group"] = _group_name(r)
    milestones = _checked(store, "milestones", preview, "period, milestone_id")
    names = {r["entity_id"]: r["name_en"] for r in store.query("SELECT entity_id, name_en FROM entities")}
    for m in milestones:
        m["year"], m["stage_name"] = int(m["period"][:4]), STAGES[m["stage"]]
        m["company"] = COMPANIES.get(m["entity_id"], (names[m["entity_id"]],))[0]
        m["segment_name"] = SEGMENTS[m["segment"]]
    if not (policies and investments and milestones):
        raise ValueError("Policy & Progress: policies, investments or milestones not yet checked")
    companies = _companies(read, investments, milestones)
    panel = _panel(companies, yuan)
    funds = _funds(read, investments)

    paid_segments = [s for s in SEGMENTS if any(r["paid"] and r["segment"] == s for r in investments)]
    paid = [{"name": SEGMENTS[s], "links": [], "values": [
        _sum(investments, segment=s, year=y) or None for y in YEARS]} for s in paid_segments]

    industry = {code: series("industry_sales", code) for code in ("CN_IC", *INDUSTRY)}
    world = series("market_size", "WLD")
    chips = series("trade_import_value", product="8542", partner="WLD")
    machines = series("trade_import_value", product="848620", partner="WLD")
    output = series("ic_output")
    capacity = {code: series("wafer_capacity", code) for code in FOUNDRIES}
    lines = {
        "index": [_line("China’s chip industry sales", industry["CN_IC"], base=industry["CN_IC"],
                        years=YEARS),
                  _line("World semiconductor sales", world, base=world, years=YEARS)],
        "industry": [_line(name, industry[code], 10**9, years=YEARS)
                     for code, name in INDUSTRY.items()],
        "industry_total": [_line("China’s chip industry sales", industry["CN_IC"], 10**9, years=YEARS)],
        "world": [_line("World semiconductor sales", world, 10**9, years=YEARS)],
        "capacity": [_line(name, capacity[code], 1000, years=YEARS)
                     for code, name in FOUNDRIES.items()],
        "node": [_line("SMIC", series("node_revenue_share_28nm", "CO_SMIC"), years=YEARS)],
        "output": [_line("Output", output, 10**9, years=YEARS)],
        "chips": [_line("Chip imports", chips, 10**9, years=YEARS)],
        "machines": [_line("Machine imports", machines, 10**9, years=YEARS)],
        "paid": paid, "panel": panel["segments"], "panel_total": [panel["revenue"]],
        "grants": [panel["grants"]],
    }
    charts = {
        "index": _chart("line", "Index of chip industry sales in China and semiconductor sales in "
                        "the world", lines["index"], places=0)
                 | {"labels": [{"labelYear": 2020, "labelShift": -14},
                               {"labelYear": 2019, "labelShift": 28, "labelAnchor": "start"}]},
        "paid": _chart("stack", "Documented state payments to chip companies by segment", paid,
                       " billion"),
        "industry": _chart("stack", "Sales of China’s chip industry", lines["industry"], " billion",
                           places=0),
        "capacity": _chart("line", "Wafer capacity of SMIC and Hua Hong", lines["capacity"],
                           " thousand", places=0)
                    | {"labels": [{"labelYear": 2021, "labelShift": -14},
                                  {"labelYear": 2020, "labelShift": 24, "labelAnchor": "start"}]},
        "node": _chart("bar", "SMIC’s revenue from 28 nm and below", lines["node"], "%"),
        "panel": _chart("line", "Revenue of listed companies", lines["panel"], " billion"),
        "grants": _chart("bar", "Government grants of listed companies", lines["grants"], " billion",
                         places=2),
    }
    for c in companies:
        for i, line in enumerate(c["lines"]):
            charts[f"{c['code']}-{i}"] = _chart(
                "line", line["name"], [line], " million",
                places=0 if max(v or 0 for v in line["values"]) >= 1000 else 1)
    last = {k: _latest(v[0], YEARS) for k, v in lines.items() if k not in ("paid", "panel")}
    last["world_index"] = _latest(lines["index"][1], YEARS)
    last["hua_hong_capacity"] = _latest(lines["capacity"][1], YEARS)

    totals = {"paid": _sum(investments), "payments": sum(1 for r in investments if r["paid"]),
              "pledged": float(sum(r["yuan"] for r in investments if r["pledged"]) / 10**9),
              "pledges": sum(1 for r in investments if r["pledged"]),
              "pledged_paid": _paid_under_commitments(investments),
              "not_counted": sum(1 for r in investments if r["status"] == "Not counted"),
              "early": sum(_sum(investments, year=y) for y in YEARS if y <= 2018),
              "late": sum(_sum(investments, year=y) for y in YEARS if y > 2018)}
    links = _links(store, preview, policies)
    totals["links"] = len(links)
    for grade in GRADES:
        totals[f"funding_{grade}"] = sum(1 for r in links if r["funding_grade"] == grade)
        totals[f"outcome_{grade}"] = sum(1 for r in links if r["outcome_grade"] == grade)

    segments = [{"key": key, "name": name,
                 "paid": _sum(investments, segment=key),
                 "payments": sum(1 for r in investments if r["paid"] and r["segment"] == key),
                 "companies": [c for c in companies if c["segment"] == key],
                 "milestones": [m for m in milestones if m["segment"] == key]}
                for key, name in SEGMENTS.items()]
    return {
        "preview": preview, "all_years": YEARS, "first": FIRST, "final": LAST,
        "kinds": POLICY_KINDS, "kind_names": [(k, v["name"]) for k, v in POLICY_KINDS.items()],
        "segments": segments, "grades": GRADES,
        "policies": policies, "investments": investments, "milestones": milestones, "links": links,
        "findings": [f for f in _checked(store, "findings", preview, "position")
                     if not f["topic"].startswith("controls")],  # shown on the Post-Shock page
        "funds": funds,
        "companies": companies, "panel": panel, "lines": lines, "charts": charts, "last": last,
        "totals": totals,
        # Money named as missing from the totals.
        "gap_suzhou": _left_out(investments, "I069"),
        "gap_nexchip": _left_out(investments, "I086", "I087"),
        "by_level": _ranked(investments, "level", LEVELS), "by_city": _ranked(investments, "city"),
        "by_group": _ranked(investments, "group"),
        "by_segment": _ranked(investments, "segment", SEGMENTS),
        "downloads": _downloads(policies, investments, milestones, links),
        "used": list(read.used.values()),
    }


def _downloads(policies: list[dict], investments: list[dict], milestones: list[dict],
               links: list[dict]) -> dict[str, list[dict]]:
    """The four tables as visitors can download them."""
    def pick(rows: list[dict], *columns: str) -> list[dict]:
        return [{c: r[c] for c in columns} for r in rows] or [dict.fromkeys(columns)]

    for r in investments:
        r["value_cny_converted"] = r["yuan"] and round(r["yuan"], 2)
    source = ("source_url", "document_title", "locator", "quote_original")
    return {
        "policies": pick(policies, "policy_id", "issued_on", "published_on", "level", "place",
                         "category", "issuer", "title_en", "title_original", "document_number",
                         "objectives", "segments", "financial_commitment", "mechanism",
                         "beneficiaries", "significance", "page_url", "locator", "source_note",
                         "checked_by", "check_note"),
        "state-investments": pick(investments, "investment_id", "investor_id", "investor",
                                  "level_name", "recipient", "group", "segment", "city", "project",
                                  "form", "amount_original", "unit_original", "currency",
                                  "shares_original", "price_original",
                                  "value_cny_converted", "agreed_on", "completed_on", "paid_by_year", "stage",
                                  "counted", "overlap_note", "notes", *source, "checked_by",
                                  "check_note"),
        "technology-milestones": pick(milestones, "milestone_id", "entity_id", "company", "segment",
                                      "period", "stage", "title_en", "notes", *source,
                                      "checked_by", "check_note"),
        "policy-links": pick(links, "link_id", "policy_id", "mechanism", "institution",
                             "beneficiary", "project", "outcome", "funding_grade",
                             "outcome_grade", "reasoning", "evidence", "checked_by", "check_note"),
    }
