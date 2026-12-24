"""The Case Studies page: what is calculated, and whether the text still holds."""

import re

import pytest
from conftest import ROOT

from chinasemicon import case_page
from chinasemicon.store import open_store

LAST = case_page.LAST


@pytest.fixture(scope="module")
def page():
    with open_store(ROOT) as store:
        return case_page.collect(store)


@pytest.fixture(scope="module")
def html():
    return (ROOT / "docs" / "case-studies.html").read_text(encoding="utf-8")


def test_every_record_shown_was_checked_by_someone_else(page):
    rows = [r for group in page["records"].values() for r in group]
    with open_store(ROOT) as store:
        assert len(rows) == store.query("SELECT count(*) AS n FROM case_records")[0]["n"]
    for r in rows:
        assert r["checked_by"] and r["checked_by"] != r["recorded_by"] and r["check_note"], r
        assert r["quote_original"] and r["page_url"].startswith("https://")
    assert all(r["verification_status"] in ("source_checked", "corroborated") for r in page["used"])


def test_ymtc_has_no_figure_before_its_accounts_begin(page):
    for key in ("index", "profit", "capex", "research", "intensity", "staff", "top5"):
        values = page["at"][key]["YMTC"]
        assert all(values[y] is None for y in case_page.YEARS if y < case_page.SINCE), key
        assert all(values[y] is not None for y in range(case_page.SINCE, LAST + 1)), key
    assert all(r["cells"]["YMTC"] is None for r in page["dashboard"] if r["year"] < case_page.SINCE)


def test_part_of_2026_is_never_shown_as_a_year(page):
    assert max(r["year"] for r in page["dashboard"]) == LAST
    assert max(case_page.YEARS) == LAST


def test_the_dates_of_the_measures_are_right(page):
    dates = {i: page["by_id"][i]["dated_on"] for i in ("CS_L03", "CS_L12", "CS_L13")}
    assert dates == {"CS_L03": "2020-12-18", "CS_L12": "2022-10-07", "CS_L13": "2022-12-16"}

    def quarter(year, month, day):  # quarter n of the chart reaches from n - 0.5 to n + 0.5
        first = 3 * ((month - 1) // 3) + 1
        return (year - 2014) * 4 + (month - 1) // 3 - 0.5 + ((month - first) * 30.4 + day) / 91.3
    assert case_page.LISTED["at"] == pytest.approx(quarter(2020, 12, 18), abs=0.05)
    assert case_page.RULES["at"] == pytest.approx(quarter(2022, 10, 7), abs=0.05)
    assert case_page.HUAWEI["at"] == pytest.approx(quarter(2020, 9, 15), abs=0.05)
    assert case_page.QUARTERS[27] == "2020-Q4" and case_page.QUARTERS[-1] == "2026-Q3"


def test_quarters_agree_with_the_years(page):
    revenue, yearly = page["at"]["q_revenue"]["Revenue"], page["at"]["early"]["Revenue"]
    for year in range(2014, 2021):
        assert sum(revenue[f"{year}-Q{q}"] for q in range(1, 5)) == pytest.approx(yearly[year], abs=0.002)


def test_sales_keep_total_and_parts_apart(page):
    sales = {(s["supplier"], s["buyer"]): s["years"] for s in page["sales"]}
    # The prospectus prints a total for 2021; the annual report prints the companies.
    assert sales["Hwatsing", "YMTC"][2021]["value"] == pytest.approx(534.2, abs=0.1)
    assert sales["Hwatsing", "YMTC"][2021]["value"] / sales["Hwatsing", "SMIC"][2021]["value"] > 9.5
    for key, years in sales.items():
        if len(years) > 1 and key != ("AMEC", "SMIC"):
            assert years[max(years)]["value"] > years[min(years)]["value"], key


def test_the_text_still_holds(page):
    at = page["at"]
    margin, use, node = (at["q_margin"]["Gross margin"], at["q_use"]["Use of capacity"],
                         at["q_node"]["28 nm and below"])
    after = [use[f"2021-Q{q}"] for q in range(1, 5)] + [use["2022-Q1"]]
    assert min(after) == use["2021-Q1"] and max(after) == use["2022-Q1"]
    assert min(v for v in use.values() if v) == use["2023-Q1"]
    since = [v for q, v in margin.items() if q > "2020-Q4"]
    assert max(since) == margin["2022-Q1"] and min(since) in (margin["2024-Q1"], margin["2024-Q2"])
    assert margin["2022-Q1"] > 2 * margin["2020-Q4"]
    assert margin["2024-Q1"] / margin["2022-Q1"] == pytest.approx(1 / 3, abs=0.02)
    assert node["2020-Q4"] / node["2020-Q3"] == pytest.approx(1 / 3, abs=0.02)
    assert at["q_capacity"]["Capacity"]["2026-Q3"] > 2 * at["q_capacity"]["Capacity"]["2020-Q4"]
    usa = at["q_america"]["North America"]
    assert usa["2014-Q1"] - usa["2020-Q3"] > usa["2020-Q3"] - usa["2026-Q3"]
    for firm in ("SMIC", "YMTC"):
        capex = at["capex"][firm]
        assert capex[2023] < capex[2024] < capex[2025]
    assert -at["profit"]["YMTC"][2023] > at["index"]["YMTC"][2023]
    assert min(at["profit"]["SMIC"][y] for y in range(2018, LAST + 1)) > 0
    assert at["early"]["Investment"][2020] > at["early"]["Revenue"][2020]
    assert all(at["early"]["Investment"][y] < at["early"]["Revenue"][y] for y in range(2014, 2020))
    peers = at["nand_peers"]
    assert all(peers[n][2023] < 0 and peers[n][2024] > 30 for n in ("SK hynix", "Micron", "Kioxia"))
    foundry = at["foundry_peers"]
    assert foundry["TSMC"][LAST] - foundry["SMIC"][LAST] > foundry["TSMC"][2023] - foundry["SMIC"][2023]
    staff = at["staff"]["SMIC"]
    assert 0.74 < staff[2021] / staff[2020] < 0.77 and staff[2022] > 2300
    revenue = at["index"]["SMIC"]
    assert revenue[LAST] / revenue[2022] == pytest.approx(1.36, abs=0.02)
    assert at["research"]["YMTC"][LAST] > at["research"]["SMIC"][LAST]
    grants = at["grants"]["SMIC"]
    assert max(grants, key=lambda y: grants[y] or 0) == 2020
    ymtc, capital = page["ymtc"], page["ymtc"]["registered_capital"]
    assert ymtc["net_profit_parent"]["2026-Q1"] > sum(
        ymtc["net_profit_parent"][y] for y in ("2024", "2025"))
    assert capital["2023"] - capital["2022"] > (capital["2024"] - capital["2016"]) / 2
    paid = page["capital"]["SMIC"]
    assert sum(v for y, v in paid.items() if y <= 2020) > 0.8 * sum(paid.values())
    assert sorted(paid, key=paid.get)[-2:] == [2018, 2020]


def test_every_chart_has_a_reading_and_a_source(html):
    figures = re.findall(r'<figure class="panel">.*?</figure>', html, re.S)
    assert len(figures) >= 15
    for f in figures:
        assert f.count('class="reading"') == 1 and "chart-source" in f, f[:200]
        assert "<table" in f or "bars" in f
        words = re.sub(r"<[^>]+>", " ", f.split('class="reading"')[1].split("</div>")[0]).split()
        assert 25 <= len(words) <= 90, " ".join(words)
    assert "undefined" not in html and ">None<" not in html and "Preview." not in html
    assert "API" not in re.sub(r"<[^>]+>", " ", html)


def test_links_within_the_page_have_a_target(html):
    ids = set(re.findall(r'\bid="([^"]+)"', html))
    assert not [a for a in re.findall(r'href="#([^"]+)"', html) if a not in ids]
    assert len(ids) == len(re.findall(r'\bid="([^"]+)"', html))


def test_downloads_are_separate_for_each_firm():
    for firm, code in (("smic", "CO_SMIC"), ("ymtc", "CO_YMTC")):
        rows = (ROOT / "docs/data" / f"case-studies-{firm}.csv").read_text("utf-8").splitlines()
        assert len(rows) > 50 and all(f",{code}," in r for r in rows[1:])
