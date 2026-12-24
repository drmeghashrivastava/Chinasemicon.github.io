"""The Legacy and Memory Chip Industry page: what is calculated, and whether the text still holds."""

import re

import pytest
from conftest import ROOT

from chinasemicon import legacy_page
from chinasemicon.store import open_store

LAST = legacy_page.LAST


@pytest.fixture(scope="module")
def page():
    with open_store(ROOT) as store:
        return legacy_page.collect(store)


@pytest.fixture(scope="module")
def html():
    return (ROOT / "docs" / "legacy-memory-chips.html").read_text(encoding="utf-8")


def test_every_record_shown_was_checked_by_someone_else(page):
    for rows in page["evidence"].values():
        for r in rows:
            assert r["checked_by"] and r["checked_by"] != r["recorded_by"] and r["check_note"], r
            assert r["quote_original"] and r["page_url"].startswith("https://")
    assert all(r["verification_status"] in ("source_checked", "corroborated") for r in page["used"])


def test_totals_have_the_same_members_every_year(page):
    total, parts = page["at"]["index"]["Five legacy chip makers"], page["at"]["legacy_revenue"]
    assert total[2019] is None  # two of the five have no accounts before 2020
    for year in range(legacy_page.BASE, LAST + 1):
        assert total[year] == pytest.approx(sum(v[year] for v in parts.values()))
    assert page["at"]["index"]["CXMT and YMTC"][2022] is None


def test_dollar_accounts_are_a_separate_line(page):
    for key in ("legacy_revenue", "legacy_profit"):
        assert page["charts"][key]["breaks"] == {"Hua Hong": 2020}
    assert page["at"]["legacy_revenue"]["Hua Hong"][2019] == pytest.approx(6.44, abs=0.01)


def test_price_and_volume_give_the_printed_change_in_revenue(page):
    printed = {"ddr": {2023: 23.89, 2024: 73.71, 2025: 515.36},
               "lpddr": {2023: 5.29, 2024: 193.04, 2025: 105.59}, "nand": {2024: 182.81, 2025: 42.08}}
    for key, changes in printed.items():
        price, volume = page["at"][key]["Price"], page["at"][key]["Volume"]
        for year, change in changes.items():
            grown = price[year] * volume[year] / price[year - 1] / volume[year - 1] - 1
            assert grown * 100 == pytest.approx(change, abs=0.1)


def test_calculated_wafer_price_follows_the_printed_one(page):
    price = page["at"]["price"]["Hua Hong"]
    assert price[2022] == 3914.85 and price[2019] is None
    assert price[2023] == pytest.approx(15_360_130_503.25 / 4_102_725)


def test_supplier_series_keep_one_basis(page):
    polishing = page["at"]["polishing"]
    # The prospectus total and the sum of the companies agree for YMTC in 2021.
    assert polishing["YMTC"][2021] == pytest.approx(534.2351, abs=0.01)
    assert polishing["YMTC"][2024] is None  # no longer a related party, so not printed
    assert polishing["Hua Hong"][2020] is None
    assert [o["name"] for o in page["orders"]] == ["YMTC", "Hua Hong", "SMIC"]


def test_statements_in_the_text_hold(page):
    at = page["at"]
    for key in ("legacy_profit", "design_profit"):
        assert all(v[2023] < v[2022] for v in at[key].values()), key
    assert all(f["times"] > 1 for f in page["firms"])
    five = at["index"]["Five legacy chip makers"]
    assert all(v[LAST] > five[LAST] for v in at["memory_revenue"].values())
    assert 1.9 < at["index"]["CXMT and YMTC"][LAST] / five[LAST] < 2.2
    assert five[LAST] / five[2020] == pytest.approx(3, abs=0.05)
    assert all(v[LAST] / v[2018] > 1.95 for v in at["sold"].values())
    assert at["sold"]["Hua Hong"][2023] >= at["sold"]["Hua Hong"][2022]
    for o in page["orders"]:
        assert o["years"][1]["value"] > o["years"][0]["value"]
    assert min(v for v in at["chain"]["Purchases"].values() if v and v > 400) == at["chain"]["Purchases"][2023]
    growth = {f["name"]: f["growth"] for f in page["firms"]}
    assert growth["United Nova"] == max(growth[n] for n in [f["name"] for f in page["firms"] if f["group"] == "Legacy chips"])
    assert all(12.5 <= growth[n] < 18.5 for n in ("Hua Hong", "Nexchip", "CR Micro", "Silan"))
    assert growth["YMTC"] is None
    share = {s["name"]: s["value"] for s in page["share"]}
    assert 1 / share["YMTC in NAND flash"] * 100 == pytest.approx(9, abs=0.3)
    assert 1 / share["CXMT in DRAM"] * 100 == pytest.approx(18, abs=0.4)


def test_every_chart_has_a_reading_and_a_source(html):
    figures = re.findall(r'<figure class="panel">.*?</figure>', html, re.S)
    assert len(figures) >= 18
    for f in figures:
        assert f.count('class="reading"') == 1 and "chart-source" in f, f[:200]
        assert "<table" in f or "bars" in f
        words = re.sub(r"<[^>]+>", " ", f.split('class="reading"')[1].split("</div>")[0]).split()
        assert 25 <= len(words) <= 85, " ".join(words)
    assert "undefined" not in html and ">None<" not in html and "Preview." not in html
    assert 'class="chart-note"' not in html  # the researcher asked for analysis only
