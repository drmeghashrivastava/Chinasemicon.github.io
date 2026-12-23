import csv
import subprocess
from datetime import date

import pytest

from chinasemicon import pipeline
from chinasemicon.audit import audit
from chinasemicon.store import open_store


def rows(root, sql="SELECT * FROM current_observations"):
    with open_store(root) as store:
        return store.query(sql)


def run_audit(root):
    with open_store(root) as store:
        return audit(store)


def test_observation_keeps_its_provenance(root, add, record):
    assert add([record]) == {"added": 1, "unchanged": 0, "revised": 0}
    [o] = rows(root)
    assert o["value"] == 12_345_000 and o["unit"] == "CNY"
    assert (o["value_original"], o["unit_original"]) == ("1,234.5", "万元")
    assert o["source_url"] == "https://example.org/cninfo"
    assert o["publication_date"] == date(2024, 4, 30)
    assert o["reporting_year"] == 2023 and o["extraction_method"] == "pdf_table"
    assert o["verification_status"] == "unverified"
    assert run_audit(root) == ([], [])


def test_missing_publication_date_is_recorded_not_guessed(root, add, record):
    add([record], published=None)
    [o] = rows(root)
    assert o["publication_date"] is None and o["publication_date_status"] == "not_stated"


@pytest.mark.parametrize("change, message", [
    ({"value_original": "—"}, "not a single number"),
    ({"value_original": "9,999"}, "does not appear in text_original"),
    ({"unit_original": "亿美元"}, "requires CNY"),
    ({"variable_id": "profit"}, "data dictionary"),
    ({"entity_id": "CO_UNKNOWN"}, "foreign key"),
    ({"locator": ""}, "missing fields"),
    ({"text_original": ""}, "CHECK"),
    ({"period": "2013"}, "CHECK"),
    ({"period": "2023-13"}, "CHECK"),
    ({"extraction_method": "guess"}, "CHECK"),
    ({"value": "5"}, "unknown fields"),
    ({"product_code": "8542"}, "CHECK")])
def test_bad_records_are_refused_and_nothing_is_saved(root, add, record, change, message):
    good = {**record, "period": "2022"}
    with pytest.raises(ValueError, match=f"(?i){message}"):
        add([good, {**record, **change}])
    assert not (root / "data/tables/observations.csv").exists()
    assert rows(root) == []


def test_repeat_is_skipped_and_conflict_needs_a_reason(root, add, record):
    add([record])
    assert add([record])["unchanged"] == 1
    changed = {**record, "value_original": "1,300", "text_original": "1,300"}
    with pytest.raises(ValueError, match="conflicts with"):
        add([changed], content=b"restated report")
    assert add([changed], content=b"restated report", reason="重述")["revised"] == 1
    assert [o["value"] for o in rows(root)] == [13_000_000]
    assert len(rows(root, "SELECT * FROM observations")) == 2
    assert run_audit(root)[0] == []


def test_relabelled_api_cell_supersedes_the_old_record(root, add, record):
    cell = {**record, "extraction_method": "api", "locator": "data[7].value"}
    relabelled = {**cell, "entity_id": "CO_AMEC"}
    add([cell])
    with pytest.raises(ValueError, match="conflicts with"):
        add([relabelled])
    assert add([relabelled], reason="wrong company")["revised"] == 1
    assert [o["entity_id"] for o in rows(root)] == ["CO_AMEC"]


def test_verification_rules(root, add, record):
    add([record])
    add([{**record, "period": "2022"}], source="sse")
    add([record], source="hkex")
    by_key = {(o["source_id"], o["period"]): o["observation_id"] for o in rows(root)}
    main = by_key["cninfo", "2023"]

    def verify(oid, status, checker, note, evidence=None):
        with open_store(root) as store:
            pipeline.verify(store, checker, [{"observation_id": oid, "status": status,
                                              "note": note, "evidence_observation_id": evidence}])

    with pytest.raises(ValueError, match="cannot also approve"):
        verify(main, "source_checked", "extractor-agent", "ok")
    with pytest.raises(ValueError, match="different source"):
        verify(main, "corroborated", "auditor", "ok", main)
    with pytest.raises(ValueError, match="something else"):
        verify(main, "corroborated", "auditor", "ok", by_key["sse", "2022"])
    verify(main, "corroborated", "auditor", "same value", by_key["hkex", "2023"])
    assert len(rows(root, "SELECT * FROM publishable_observations")) == 1
    verify(main, "flagged", "auditor", "definition unclear")
    assert rows(root, "SELECT * FROM publishable_observations") == []


def test_audit_detects_tampering(root, add, record):
    add([record])
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "add", "data/tables"], cwd=root, check=True)
    subprocess.run([*git, "commit", "-qm", "x"], cwd=root, check=True)
    assert run_audit(root)[0] == []

    path = root / "data/tables/observations.csv"
    path.write_text(path.read_text("utf-8").replace("12345000", "99945000"), "utf-8")
    next((root / "data/raw/cninfo").iterdir()).write_bytes(b"changed")
    errors = "\n".join(run_audit(root)[0])
    assert "append-only" in errors
    assert "does not match its recorded hash" in errors
    assert "does not follow from the original value" in errors


def test_audit_warnings(root, add, record):
    add([record, {**record, "period": "2022", "value_original": "1", "text_original": "1"}])
    add([{**record, "value_original": "1,500", "text_original": "1,500"}], source="sse")
    errors, warnings = run_audit(root)
    assert errors == []
    assert any("sources differ" in w for w in warnings)
    assert any("tenfold" in w for w in warnings)


def test_reported_figure_cannot_predate_its_year(root, add, record):
    add([record], published=date(2022, 12, 31))
    assert "published before" in run_audit(root)[0][0]


def test_audit_reconciles_trade_totals(root, add):
    def trade(code, partner, value):
        return {"variable_id": "trade_import_value", "entity_id": "CHN", "counterparty_id": partner,
                "hs_edition": "HS2022", "product_code": code, "period": "2023", "basis": "reported",
                "value_original": str(value), "unit_original": "USD", "locator": "x",
                "extraction_method": "api"}

    partners = [trade("8486", p, 10) for p in ("USA", "JPN", "NLD", "KOR", "SGP", "DEU")]
    add([trade("8486", "WLD", 60), trade("848620", "WLD", 50), *partners], source="un_comtrade")
    [warning] = run_audit(root)[1]
    assert "8486 2023: subcodes add up to 83.3% of the total" in warning


INVESTMENT = {
    "investment_id": "I901", "investor_id": "FUND_ICF1", "recipient": "NAURA", "group_id": "CO_NAURA",
    "segment": "equipment", "project": "Share issue", "form": "share_subscription",
    "amount_original": "60,000.00", "unit_original": "万元", "currency": "CNY",
    "agreed_on": "2015-12-25", "stage": "completed", "counted": True, "locator": "PDF page 1",
    "quote_original": "大基金 60,000.00 万元", "recorded_by": "main-session"}


def write_table(root, table, *records):
    """These tables are edited as CSV files, so the tests write them the same way."""
    with open_store(root) as store:
        columns = store.columns(table)
        document = store.query("SELECT document_id FROM documents")[0]["document_id"]
    with (root / f"data/tables/{table}.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, columns, lineterminator="\n")
        writer.writeheader()
        for r in records:
            writer.writerow({"document_id": document, **r} if "document_id" in columns else r)


def add_investment(root, add, record, **change):
    add([record])
    write_table(root, "investments", {**INVESTMENT, **change})


def test_audit_checks_the_amount_against_the_quotation(root, add, record):
    add_investment(root, add, record)
    assert run_audit(root)[0] == []
    path = root / "data/tables/investments.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("大基金 60,000.00", "大基金 6,000.00"),
                    encoding="utf-8")
    assert "I901: the quotation does not contain 60,000.00" in run_audit(root)[0]


def test_payments_by_year_must_add_up_to_the_amount(root, add, record):
    millions = {"amount_original": "600.00", "unit_original": "百万元",
                "quote_original": "大基金 600.00"}
    add_investment(root, add, record, **millions, paid_by_year="2015: 500.00; 2016: 100.00")
    assert run_audit(root)[0] == []
    path = root / "data/tables/investments.csv"
    path.write_text(path.read_text(encoding="utf-8").replace("2016: 100.00", "2016: 90.00"),
                    encoding="utf-8")
    assert any("payments by year add up to" in e for e in run_audit(root)[0])


@pytest.mark.parametrize("change", [
    {"currency": None}, {"counted": False}, {"agreed_on": None}, {"checked_by": "main-session"},
    # Only documented payments are counted, and a price needs a number of shares.
    {"stage": "agreed"}, {"stage": "part_paid"}, {"price_original": "0.60"},
    {"shares_original": "100", "price_original": "0.60"}, {"paid_by_year": "in parts"}])
def test_incomplete_investments_are_refused(root, add, record, change):
    with pytest.raises(ValueError, match="CHECK"):
        add_investment(root, add, record, **change)
        rows(root)


def test_a_confirmed_link_needs_evidence_that_exists(root, add, record):
    add_investment(root, add, record)
    write_table(root, "policies", {
        "policy_id": "P901", "issued_on": "2014-09-24", "level": "central", "place": "China",
        "category": "investment_fund", "issuer": "Ministry", "title_en": "Fund",
        "title_original": "基金", "objectives": "x", "segments": "x", "financial_commitment": "x",
        "mechanism": "x", "beneficiaries": "x", "significance": "x", "locator": "x",
        "page_url": "https://example.org", "recorded_by": "main-session"})
    link = {"policy_id": "P901", "mechanism": "x", "institution": "x", "beneficiary": "x",
            "project": "x", "outcome": "x", "outcome_grade": "contextual", "reasoning": "x",
            "recorded_by": "main-session"}
    write_table(root, "policy_links",
                {**link, "link_id": "L901", "position": 1, "funding_grade": "confirmed"},
                {**link, "link_id": "L902", "position": 2, "funding_grade": "contextual",
                 "evidence": "I901; M99"})
    assert run_audit(root)[0] == ["L901: graded confirmed without evidence",
                                  "L902: evidence M99 does not exist"]
