import copy
import json
import re
import shutil
from datetime import date

import pytest
from conftest import ROOT

from chinasemicon import case_page, legacy_page, pipeline, policy_page, shock_page, site
from chinasemicon.store import open_store

YEARS = range(2014, 2017)
EVENT = {
    "event_id": "E1", "event_date": date(2015, 5, 8), "date_basis": "issued",
    "published_on": date(2015, 5, 19), "track": "china_industrial", "issuer": "State Council",
    "title_en": "A plan", "title_original": "计划", "summary": "A </script> in a summary.",
    "segments": "Design", "locator": "p. 1", "page_url": "https://example.org/plan",
    "recorded_by": "editor", "checked_by": None, "check_note": None,
}


def _trade(variable, year, value, product, partner="WLD"):
    return {"variable_id": variable, "entity_id": "CHN", "counterparty_id": partner,
            "hs_edition": "HS2012", "product_code": product, "period": str(year),
            "basis": "reported", "value_original": str(value), "unit_original": "USD",
            "locator": "row 1", "extraction_method": "api"}


def _figure(variable, entity, period, value, unit, partner=None):
    return {"variable_id": variable, "entity_id": entity, "counterparty_id": partner,
            "period": str(period), "basis": "reported", "value_original": str(value),
            "unit_original": unit, "text_original": f"row | {value}", "locator": "p. 1",
            "extraction_method": "pdf_text"}


@pytest.fixture
def filled(root, add):
    """Made-up figures for every part of the page, all of them verified."""
    shutil.copytree(ROOT / "site", root / "site")
    trade, output = [], []
    for i, year in enumerate(YEARS):
        trade += [_trade("trade_import_value", year, 1000 + i, "8542"),
                  _trade("trade_export_value", year, 500 + i, "8542"),
                  _trade("trade_import_value", year, 400, "854232"),
                  _trade("trade_export_value", year, 200, "854232"),
                  _trade("trade_import_value", year, 200 * (i + 1), "848620"),
                  _trade("trade_import_value", year, 100, "854231", "KOR")]
        trade += [_trade("trade_import_value", year, 50, product, partner)
                  for product in ("848620", "854232") for partner in site.PARTNERS[product]]
        trade += [_trade("trade_import_value", year, 10, "854231", partner)
                  for partner in site.PARTNERS["8542"] if partner != "KOR"]
        output.append({"variable_id": "ic_output", "entity_id": "CHN", "period": str(year),
                       "basis": "preliminary", "value_original": str(1000 + 100 * i),
                       "unit_original": "亿块",
                       "text_original": f"集成电路 | 亿块 | {1000 + 100 * i} | {[5, 10, 30][i]}.0",
                       "locator": "table 1", "extraction_method": "html_table"})
    # NAURA has published for longer than the others, which start in 2015.
    makers = [_figure(variable, code, year, value, "亿元") for code in site.MAKERS
              for variable, value in (("revenue", 10), ("rnd_expenditure", 2))
              for year in (YEARS if code == "CO_NAURA" else YEARS[1:])]
    makers += [_figure("equipment_units_produced", "CO_PIOTECH", 2016, 12, "台"),
               _figure("equipment_units_sold", "CO_PIOTECH", 2016, 9, "台")]
    foreign = [_figure("revenue_from_china_share", code, 2016, 20, "%")
               for code in site.FOREIGN if code != "CO_TEL"]
    foreign += [_figure("revenue_from_china_jpy", "CO_TEL", 2015, 100, "百万円"),
                _figure("equipment_segment_sales_jpy", "CO_TEL", 2015, 400, "百万円"),
                _figure("revenue_jpy", "CO_TEL", 2016, 1000, "百万円")]
    foreign += [_figure("revenue_from_china_jpy", "CO_TEL", f"2016-Q{q}", 100, "百万円")
                for q in range(1, 5)]
    other = [_figure(v, "CHN", 2022, 10, "%") for v in site.CAPACITY]
    other += [_figure("fab_capacity_share", "CHN", 2015, 12, "%"),
              _figure("equipment_sales", "CHN", 2015, 49, "亿美元"),
              _figure("node_revenue_share_28nm", "CO_SMIC", 2015, 1.5, "%"),
              _figure("dram_market_share", "CO_CXMT", "2025-Q4", 7, "%")]
    other += [_figure("eda_market_share", code, 2020, 20, "%", "CHN")
              for code in site.DESIGN_SOFTWARE]
    other += [_figure(v, code, 2015, value, unit) for code in site.FOUNDRIES
              for v, value, unit in (("wafer_capacity", 1000, "wafers/month"),
                                     ("capacity_utilisation", 90, "%"))]
    add(trade, source="un_comtrade", content=b"trade")
    add(output, source="nbs", content=b"output")
    add(makers, source="cninfo", content=b"makers")
    add(foreign, source="tel_ir", content=b"foreign")
    add(other, source="sia", content=b"other")
    with open_store(root) as store:
        pipeline.verify(store, "checker", [
            row | {"status": "source_checked", "note": "matches"}
            for row in store.query("SELECT observation_id FROM current_observations")])
    return root


@pytest.fixture(scope="module")
def policy():
    """The Policy & Progress page from the real tables. Unchecked rows may be included."""
    with open_store(ROOT) as store:
        return policy_page.collect(store, preview=True)


@pytest.fixture(scope="module")
def shock():
    with open_store(ROOT) as store:
        return shock_page.collect(store, preview=True)


@pytest.fixture(scope="module")
def legacy():
    with open_store(ROOT) as store:
        return legacy_page.collect(store, preview=True)


@pytest.fixture(scope="module")
def case():
    with open_store(ROOT) as store:
        return case_page.collect(store, preview=True)


@pytest.fixture
def buildable(filled, policy, shock, legacy, case, monkeypatch):
    """The made-up homepage beside the other real pages, which need far more data."""
    monkeypatch.setattr(policy_page, "collect", lambda *_: copy.deepcopy(policy) | {"preview": False})
    monkeypatch.setattr(shock_page, "collect", lambda *_: copy.deepcopy(shock) | {"preview": False})
    monkeypatch.setattr(legacy_page, "collect", lambda *_: copy.deepcopy(legacy) | {"preview": False})
    monkeypatch.setattr(case_page, "collect", lambda *_: copy.deepcopy(case) | {"preview": False})
    return filled


def _collect(root, **options):
    with open_store(root) as store:
        return site.collect(store, **options)


def _values(page, group, name):
    """The figures for 2014, 2015 and 2016."""
    return next(line for line in page["lines"][group] if line["name"] == name)["values"][:3]


def test_shares_use_partner_subheadings(filled):
    page = _collect(filled)
    # The heading 8542 is the sum of its subheadings: (100 + 50) of 1000.
    assert _values(page, "origin_chips", "South Korea")[0] == pytest.approx(15)
    assert _values(page, "origin_machines", "United States") == pytest.approx([25, 12.5, 50 / 6])
    assert _values(page, "index", "Machine imports") == pytest.approx([100, 200, 300])


def test_totals_need_every_company(filled):
    page = _collect(filled)
    assert _values(page, "revenue", "AMEC") == [None, 1, 1]  # a gap is not a zero
    assert page["totals"]["revenue"]["values"][:3] == [None, 5, 5]
    assert page["intensity"] == {2015: pytest.approx(20), 2016: pytest.approx(20)}


def test_tokyo_electron_share_uses_segment_then_quarters(filled):
    page = _collect(filled)
    assert _values(page, "foreign", "Tokyo Electron") == [None, pytest.approx(25), pytest.approx(40)]
    with open_store(filled) as store:
        row = store.query("SELECT observation_id FROM current_observations WHERE period = '2016-Q2'")
        pipeline.verify(store, "checker", [row[0] | {"status": "flagged", "note": "doubtful"}])
    # A year with a missing quarter is left out, not calculated from three.
    assert _values(_collect(filled), "foreign", "Tokyo Electron") == [None, pytest.approx(25), None]


def test_unchecked_figure_stops_the_build(filled, add):
    add([_figure("equipment_sales", "CHN", 2016, 64.6, "亿美元")], source="cninfo", content=b"new")
    with pytest.raises(ValueError, match="not yet verified for .'2016'."):
        _collect(filled)
    assert _values(_collect(filled, preview=True), "demand", "Purchases") == [None, 4.9, 6.46]


def test_missing_trade_or_output_figure_stops_the_build(filled):
    with open_store(filled) as store:
        row = store.query("SELECT observation_id FROM current_observations "
                          "WHERE variable_id = 'ic_output' AND period = '2015'")[0]
        pipeline.verify(store, "checker", [row | {"status": "flagged", "note": "doubtful"}])
    with pytest.raises(ValueError, match="ic_output: no verified figure for .2015."):
        _collect(filled)
    assert _collect(filled, preview=True)["preview"] is True


def test_milestone_is_published_only_after_an_independent_check(filled, add):
    def save(**changes):
        with open_store(filled) as store:
            document = store.query("SELECT document_id FROM documents LIMIT 1")[0]["document_id"]
            store.con.execute("DELETE FROM policy_events")
            event = EVENT | {"document_id": document} | changes
            store.con.execute(
                f"INSERT INTO policy_events ({', '.join(event)}) "
                f"VALUES ({', '.join('?' * len(event))})", list(event.values()))
            return site.collect(store)["events"]

    assert save() == []
    assert [e["period"] for e in save(checked_by="checker", check_note="matches")] == ["2014–2017"]
    with pytest.raises(Exception, match="CHECK"):
        save(checked_by="editor", check_note="checked my own work")
    with pytest.raises(Exception, match="CHECK"):
        save(checked_by="checker")


def test_barrier_is_published_only_after_an_independent_check(filled):
    barrier = {"barrier_id": "B1", "position": 1, "area": "Etching", "title_en": "A barrier",
               "summary": "Few suppliers.", "quote_original": "壁垒", "locator": "p. 1",
               "recorded_by": "editor", "checked_by": None, "check_note": None}

    def save(**changes):
        with open_store(filled) as store:
            document = store.query("SELECT document_id FROM documents LIMIT 1")[0]["document_id"]
            row = barrier | {"document_id": document} | changes
            store.con.execute(
                f"INSERT INTO substitution_barriers ({', '.join(row)}) "
                f"VALUES ({', '.join('?' * len(row))})", list(row.values()))
            return [b["barrier_id"] for b in site.collect(store)["barriers"]]

    assert save() == []
    assert save(checked_by="checker", check_note="matches") == ["B1"]
    with pytest.raises(Exception, match="CHECK"):
        save(checked_by="editor", check_note="checked my own work")


def test_revised_base_is_reported_but_never_stored(filled):
    # Growth of 10% to 1100 agrees with 1000 in 2014. Growth of 30% to 1200 implies 923 in 2015.
    page = _collect(filled)
    assert [(b["year"], b["published"], round(b["implied"], 1)) for b in page["implied_base"]] == [
        (2015, 110.0, 92.3)]
    assert _values(page, "output", "Output") == [100.0, 110.0, 120.0]
    assert page["chained_output"] == pytest.approx(1.1 * 1.3)


def test_build_writes_page_and_data(buildable):
    with open_store(buildable) as store:
        target = site.build(store)
    html = target.read_text("utf-8")
    assert "Preview." not in html
    data = json.loads(re.search(r'id="chart-data">(.*?)</script>', html, re.S)[1])
    assert data["years"] == list(range(2014, 2027))
    assert "Data unavailable" in html
    rows = (buildable / "docs/data/home-observations.csv").read_text("utf-8").splitlines()
    with open_store(buildable) as store:
        assert len(rows) == 1 + len(store.query("SELECT 1 FROM current_observations"))
    assert all("source_checked" in r for r in rows[1:])


def test_every_page_has_the_same_five_menu_items(buildable):
    with open_store(buildable) as store:
        site.build(store)
    names = ["Home", "Policy &amp; Progress", "Post-Shock Period",
             "Legacy and Memory Chip Industry", "Case Studies"]
    for item in site.SITE_PAGES:
        html = (buildable / "docs" / item["file"]).read_text("utf-8")
        menu = re.search(r'<nav class="site-nav".*?</nav>', html, re.S)[0]
        links = re.findall(r'<a href="([^"#]+)"( aria-current="page")?>(.*?)</a>', menu)
        assert [name for _, _, name in links] == names and menu.count("<a ") == 5
        assert [file for file, current, _ in links if current] == [item["file"]]
        for file, _, _ in links:
            assert (buildable / "docs" / file).is_file()


def test_rounding_matches_the_browser():
    assert site._one_decimal(101.55) == "101.6"
    assert site._one_decimal(1234.0) == "1,234.0"


def test_interpretation_notes_still_fit_the_data():
    """The "What it means" notes put some quantities in words. If this fails after a data
    update, rewrite the note concerned before publishing."""
    with open_store(ROOT) as store:
        page = site.collect(store)
    lines = {k: {line["name"]: line["values"] for line in v} for k, v in page["lines"].items()}
    end = page["latest"] - site.FIRST
    trade, memory = lines["trade"], lines["memory"]
    gap = [a - b for a, b in zip(trade["Imports"][:end + 1], trade["Exports"])]
    memory_gap = [a - b for a, b in zip(memory["Imports"][:end + 1], memory["Exports"])]
    assert gap[end] > gap[0] and memory_gap[end] < memory_gap[0]
    assert 1.9 < trade["Imports"][end] / trade["Exports"][end] < 2.2
    assert .25 < memory["Imports"][end] / trade["Imports"][end] < .33
    machines = lines["origin_machines"]
    assert machines["United States"][end] < machines["United States"][0] / 2
    assert sorted(machines, key=lambda n: -machines[n][end])[:2] == ["Netherlands", "Japan"]
    assert lines["origin_chips"]["Taiwan*"][end] + lines["origin_chips"]["South Korea"][end] > 50
    for year in range(end + 1):
        shares = {n: v[year] for n, v in lines["origin_memory"].items()}
        assert max(shares, key=shares.get) == "South Korea"
    for name, values in lines["foreign"].items():
        known = [v for v in values[2024 - site.FIRST:] if v is not None]
        assert known[-1] < known[0], name
    assert lines["revenue"]["NAURA"][end] > page["totals"]["revenue"]["values"][end] / 2
    pairs = []
    for maker in page["units"]["makers"]:
        made, sold = maker["made"], maker["sold"]
        assert made[max(made)]["value"] > made[min(made)]["value"], maker["name"]
        pairs += [made[y]["value"] > sold[y]["value"] for y in made]
    assert sum(pairs) > len(pairs) / 2
