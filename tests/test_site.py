import json
import re
import shutil
from datetime import date

import pytest
from conftest import ROOT

from chinasemicon import pipeline, site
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


@pytest.fixture
def filled(root, add):
    """Three years of made-up figures, all of them verified."""
    shutil.copytree(ROOT / "site", root / "site")
    trade, output = [], []
    for i, year in enumerate(YEARS):
        trade += [_trade("trade_import_value", year, 1000 + i, "8542"),
                  _trade("trade_export_value", year, 500 + i, "8542"),
                  _trade("trade_import_value", year, 200 * (i + 1), "848620"),
                  _trade("trade_import_value", year, 50, "848620", "USA"),
                  _trade("trade_import_value", year, 100, "854231", "KOR"),
                  _trade("trade_import_value", year, 150, "854232", "KOR")]
        output.append({"variable_id": "ic_output", "entity_id": "CHN", "period": str(year),
                       "basis": "preliminary", "value_original": str(1000 + 100 * i),
                       "unit_original": "亿块",
                       "text_original": f"集成电路 | 亿块 | {1000 + 100 * i} | {[5, 10, 30][i]}.0",
                       "locator": "table 1", "extraction_method": "html_table"})
    add(trade, source="un_comtrade", content=b"trade")
    add(output, source="nbs", content=b"output")
    with open_store(root) as store:
        pipeline.verify(store, "checker", [
            row | {"status": "source_checked", "note": "matches"}
            for row in store.query("SELECT observation_id FROM current_observations")])
    return root


def _collect(root, **options):
    with open_store(root) as store:
        return site.collect(store, **options)


def test_shares_use_partner_subheadings_and_gaps_stay_empty(filled):
    page = _collect(filled)
    chips = {s["code"]: s["values"] for s in page["shares"]["chips"]}
    assert chips["KOR"][0] == pytest.approx(25)  # (100 + 150) / 1000
    assert chips["JPN"] == [None, None, None]  # no record is not a zero
    usa = next(s for s in page["shares"]["equipment"] if s["code"] == "USA")
    assert usa["values"] == pytest.approx([25, 12.5, 50 / 6])
    assert page["equipment_index"] == pytest.approx([100, 200, 300])


def test_unverified_or_missing_figure_stops_the_build(filled):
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
    assert [e["phase"] for e in save(checked_by="checker", check_note="matches")] == ["1"]
    with pytest.raises(Exception, match="CHECK"):
        save(checked_by="editor", check_note="checked my own work")
    with pytest.raises(Exception, match="CHECK"):
        save(checked_by="checker")


def test_revised_base_is_reported_but_never_stored(filled):
    # Growth of 10% to 1100 agrees with 1000 in 2014. Growth of 30% to 1200 implies 923 in 2015.
    page = _collect(filled)
    assert [(b["year"], b["published"], round(b["implied"], 1)) for b in page["implied_base"]] == [
        (2015, 110.0, 92.3)]
    assert page["output"] == [100.0, 110.0, 120.0]
    assert page["chained_output"] == pytest.approx(1.1 * 1.3)


def test_build_writes_page_and_data(filled):
    with open_store(filled) as store:
        target = site.build(store)
    html = target.read_text("utf-8")
    assert "Preview." not in html
    data = json.loads(re.search(r'id="chart-data">(.*?)</script>', html, re.S)[1])
    assert data["years"] == list(YEARS)
    assert "Data unavailable" in html
    rows = (filled / "docs/data/home-observations.csv").read_text("utf-8").splitlines()
    assert len(rows) == 1 + 6 * 3 + 3
    assert all("source_checked" in r for r in rows[1:])


def test_rounding_matches_the_browser():
    assert site._one_decimal(101.55) == "101.6"
    assert site._one_decimal(1234.0) == "1,234.0"
