"""The Post-Shock Period page: what is compared, what is calculated, and what is left empty."""

import re

import pytest
from conftest import ROOT

from chinasemicon import policy_page, shock_page
from chinasemicon.store import open_store

YEARS = shock_page.YEARS


@pytest.fixture(scope="module")
def page():
    with open_store(ROOT) as store:
        return shock_page.collect(store)


@pytest.fixture(scope="module")
def html():
    return (ROOT / "docs" / "post-shock-period.html").read_text(encoding="utf-8")


def test_every_record_shown_was_checked_by_someone_else(page):
    for r in page["measures"] + page["statements"]:
        assert r["checked_by"] and r["checked_by"] != r["recorded_by"] and r["check_note"], r
        assert r["quote_original"] and r["page_url"].startswith("https://")
    assert all(r["verification_status"] in ("source_checked", "corroborated") for r in page["used"])


def test_measures_and_effects_are_kept_apart(page):
    assert all(r["direction"] == "restriction" for r in page["measures"])
    assert all(r["direction"] in shock_page.DIRECTIONS for r in page["statements"])
    # The page shows more than one side of the story.
    assert all(page["counts"][k] for k in ("harm", "gain", "no_effect", "other_cause"))
    shown = sum(len(g["rows"]) for groups in page["effects"].values() for g in groups)
    assert shown == len(page["statements"])


def test_a_company_is_in_one_group_only(page):
    named, others = set(page["named"]["members"]), set(page["others"]["members"])
    assert named and others and not named & others
    listed = {r["company"] for r in page["measures"] if "Entity List" in r["title_en"]}
    assert named <= listed and not others & listed
    # Losing Validated End-User status is not a listing.
    assert {"AMEC", "Hua Hong"} <= others


def test_group_totals_have_the_same_members_every_year(page):
    for key, group in page["groups"].items():
        members = [c for c, (_, s) in shock_page.COMPANIES.items() if s == key]
        assert len(group["members"]) == len(members)
        for year, row in group["years"].items():
            if key in ("eda", "memory"):  # shown in millions or in a table of its own
                continue
            parts = [page["at"][f"{key}_revenue"][name][year] for name in group["members"]]
            assert None not in parts and sum(parts) == pytest.approx(row["revenue"])


def test_ratios(page):
    smic, line = page["at"]["foundry_revenue"]["SMIC"], page["at"]["foundry_margin"]["SMIC"]
    printed = {2022: 38.3, 2023: 21.9}  # Gross margin printed in SMIC's annual reports
    for year, value in printed.items():
        assert smic[year] and round(line[year], 1) == value
    for key in ("design_abroad", "packaging_abroad", "smic_customers", "origin", "foreign"):
        for values in page["at"][key].values():
            assert all(v is None or 0 < v < 100 for v in values.values()), key


def test_small_early_ratios_are_left_out(page):
    for key in ("foundry_stock", "processors_stock", "equipment_stock", "equipment_research"):
        assert all(values[2018] is None for values in page["at"][key].values())


def test_missing_years_stay_empty(page):
    assert page["at"]["design_abroad"]["GigaDevice"][2025] is None
    assert page["at"]["foundry_revenue"]["Hua Hong"][2019] is None
    assert all(len(line["values"]) == len(YEARS) for g in page["lines"].values() for line in g)


def test_every_chart_has_a_reading_a_note_and_a_source(html):
    figures = re.findall(r'<figure class="panel">.*?</figure>', html, re.S)
    assert len(figures) >= 35
    for f in figures:
        assert f.count('class="reading"') == 1 and "chart-source" in f and "chart-note" in f, f[:200]
        assert "<table" in f or "bars" in f
        words = re.sub(r"<[^>]+>", " ", f.split('class="reading"')[1].split("</div>")[0]).split()
        assert 25 <= len(words) <= 85, " ".join(words)
    assert "undefined" not in html and ">None<" not in html and "Preview." not in html


def test_series_on_different_bases_are_not_joined(page):
    assert page["charts"]["smic_customers"]["breaks"] == {"China": 2021}
    billing, office = (page["at"]["nvidia"][k] for k in ("By billing address", "By head office"))
    assert billing[2025] is None and office[2022] is None and billing[2023] != office[2023]


def test_outside_research_is_shown_on_one_page_only(page):
    with open_store(ROOT) as store:
        policy = {f["finding_id"] for f in policy_page.collect(store)["findings"]}
    studies = page["studies"]
    assert studies and all(f["checked_by"] for f in studies)
    assert not policy & {f["finding_id"] for f in studies}
