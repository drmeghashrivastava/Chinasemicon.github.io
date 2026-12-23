"""The Policy & Progress page: what is counted, what is left out, and whether the text fits."""

import re
from decimal import Decimal

import pytest
from conftest import ROOT

from chinasemicon import policy_page
from chinasemicon.store import open_store

YEARS = policy_page.YEARS


@pytest.fixture(scope="module")
def page():
    with open_store(ROOT) as store:
        return policy_page.collect(store)


def _yuan():
    convert = policy_page._Yuan.__new__(policy_page._Yuan)
    convert.per_dollar = {"CHN": {2020: {"value": Decimal(7)}}, "HKG": {2020: {"value": Decimal(8)}}}
    return convert


def test_amounts_are_converted_at_the_rate_of_the_year():
    yuan = _yuan()
    assert yuan(Decimal(100), "CNY", 2020) == 100
    assert yuan(Decimal(100), "USD", 2020) == 700
    assert yuan(Decimal(800), "HKD", 2020) == 700


def test_only_documented_payments_are_counted(page):
    rows = page["investments"]
    for r in rows:
        assert r["paid"] == (r["status"] == "Paid")
        assert not (r["paid"] and r["pledged"])
        if r["paid"]:
            assert r["stage"] == "completed" and r["yuan"] > 0 and r["year"] in YEARS
        else:
            assert r["overlap_note"]
    total = page["totals"]["paid"]
    assert total == pytest.approx(float(sum(r["yuan"] for r in rows if r["paid"])) / 10**9)
    # Every way of dividing the total adds up to it.
    for group in ("by_level", "by_city", "by_group", "by_segment"):
        assert sum(b["value"] for b in page[group]) == pytest.approx(total), group
        assert sum(b["count"] for b in page[group]) == page["totals"]["payments"], group
    by_year = sum(v or 0 for line in page["lines"]["paid"] for v in line["values"])
    assert by_year == pytest.approx(total)


def test_payments_never_exceed_the_commitment_they_belong_to(page):
    rows = {r["investment_id"]: r for r in page["investments"]}
    named = [i for r in rows.values() if r["pledged"]
             for i in set(re.findall(r"\bI\d{3}\b", r["overlap_note"]))]
    assert named and all(rows[i]["paid"] for i in named)
    assert page["totals"]["pledged_paid"] < page["totals"]["pledged"]


def test_payments_over_several_years_are_divided_as_printed(page):
    pair = [r for r in page["investments"] if r["investment_id"] in ("I022", "I023")]
    assert {r["years"] for r in pair} == {"2018–2019"}
    dollars = {2018: Decimal(565), 2019: Decimal(317)}
    by_year = {y: sum(r["yuan_by_year"][y] for r in pair) for y in dollars}
    # The implied exchange rates are those of the two years: about 6.62 and 6.91.
    assert [round(float(by_year[y] / dollars[y] / 10**6), 2) for y in dollars] == [6.62, 6.91]


def test_a_total_is_calculated_only_where_none_is_printed(page):
    for r in page["investments"]:
        if r["shares_original"]:
            assert not r["amount_original"] and " shares at " in r["printed"]
    example = next(r for r in page["investments"] if r["investment_id"] == "I081")
    assert example["yuan"] == pytest.approx(Decimal("127458120") * Decimal("27.46"))


def test_every_row_shown_was_checked_by_someone_else(page):
    for table in ("policies", "investments", "milestones", "links", "findings"):
        assert page[table]
        for r in page[table]:
            assert r["checked_by"] and r["checked_by"] != r["recorded_by"] and r["check_note"], r


def test_nothing_after_2022_is_used(page):
    assert all(p["issued_on"].year in YEARS for p in page["policies"])
    assert all(m["year"] in YEARS for m in page["milestones"])
    assert all(r["year"] in YEARS for r in page["investments"])
    assert all(len(line["values"]) == len(YEARS) for v in page["lines"].values() for line in v)


def test_company_totals_have_the_same_members_every_year(page):
    panel = page["panel"]
    assert not set(panel["members"]) & set(panel["outside"])
    assert set(panel["grant_members"]) <= set(panel["members"])
    for i in range(len(YEARS)):
        assert sum(s["values"][i] for s in panel["segments"]) == pytest.approx(
            panel["revenue"]["values"][i])


def test_interpretation_notes_still_fit_the_data(page):
    """The notes put some quantities in words. If this fails after a data update, rewrite the
    note concerned before publishing."""
    total, first = page["totals"]["paid"], {k: page[k][0]["name"] for k in ("by_group", "by_segment")}
    by = {k: {b["name"]: b["value"] for b in page[k]} for k in ("by_level", "by_city", "by_group",
                                                                "by_segment")}
    # Funds: far more capital than payments traced. National funds paid the largest part.
    assert all(f["capital"] > 2 * f["paid"] for f in page["funds"])
    assert sum(f["paid"] for f in page["funds"]) > total / 2
    # Destinations.
    assert first == {"by_group": "SMIC", "by_segment": "Foundry"}
    assert page["by_group"][1]["name"] == "Yangtze Memory (YMTC)"
    assert page["by_group"][0]["value"] + page["by_group"][1]["value"] > total / 2
    assert page["by_segment"][1]["name"] == "Memory"
    assert sum(by["by_city"][c] for c in ("Shanghai", "Wuhan", "Beijing")) > total / 2
    assert by["by_segment"]["Equipment"] + by["by_segment"]["Materials"] < total / 5
    assert "Chip design" not in by["by_segment"]
    # The largest years, and the company behind each.
    years = {y: sum(line["values"][i] or 0 for line in page["lines"]["paid"])
             for i, y in enumerate(YEARS)}
    assert sorted(sorted(years, key=years.get)[-3:]) == [2017, 2018, 2020]
    for year, name in ((2017, "Yangtze Memory (YMTC)"), (2018, "SMIC"), (2020, "SMIC")):
        amounts = {}
        for r in page["investments"]:
            if r["paid"]:
                amounts[r["group"]] = (amounts.get(r["group"], 0)
                                       + r["yuan_by_year"].get(year, 0))
        assert max(amounts, key=amounts.get) == name
    # Grants grew more slowly than sales.
    assert page["panel"]["grants_share"][-1] < page["panel"]["grants_share"][0] < 3
    # Expansion: faster than the world; design and manufacturing faster than packaging.
    china, world = page["lines"]["index"]
    assert china["values"][7] > world["values"][7]
    industry = {line["name"]: line["values"] for line in page["lines"]["industry"]}
    growth = {n: v[7] / v[0] for n, v in industry.items()}
    assert min(growth, key=growth.get) == "Packaging and testing"
    assert industry["Packaging and testing"][0] == max(v[0] for v in industry.values())
    smic, hua_hong = (line["values"] for line in page["lines"]["capacity"])
    assert (smic[-1] + hua_hong[-1]) > 2 * (smic[0] + hua_hong[0])
    # Capability.
    assert 15 < page["last"]["node"]["value"] < 20 and page["last"]["node"]["year"] == 2021
    assert not next(s for s in page["segments"] if s["key"] == "packaging")["milestones"]
    # Companies.
    grants = {c["name"]: c["grants_share"] for c in page["companies"]}
    segment = {c["name"]: c["segment"] for c in page["companies"]}
    assert all(segment[n] in ("equipment", "materials") for n in sorted(grants, key=grants.get)[-5:])
    research = {s: [c["research_share"] for c in page["companies"] if c["segment"] == s]
                for s in ("equipment", "design", "packaging")}
    assert min(research["equipment"] + research["design"]) > max(research["packaging"])
    # Mapping: the funding step is better documented than the outcome.
    assert page["totals"]["funding_confirmed"] > page["totals"]["outcome_confirmed"]
