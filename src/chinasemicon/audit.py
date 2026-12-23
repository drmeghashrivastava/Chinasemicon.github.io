"""Checks on the whole database. Errors break research integrity; warnings need review."""

import hashlib
import re
import subprocess
from pathlib import Path

from . import units
from .store import LEDGER_TABLES, Store


def _committed(root: Path, table: str) -> bytes:
    """The last committed version of a table, or nothing if it was never committed."""
    result = subprocess.run(["git", "show", f"HEAD:data/tables/{table}.csv"],
                            cwd=root, capture_output=True)
    return result.stdout if result.returncode == 0 else b""


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text)


def audit(store: Store) -> tuple[list[str], list[str]]:
    """Return (errors, warnings). Schema constraints were already checked on loading."""
    errors: list[str] = []
    warnings: list[str] = []

    for table in LEDGER_TABLES:
        path = store.csv_path(table)
        if not (path.read_bytes() if path.exists() else b"").startswith(_committed(store.root, table)):
            errors.append(f"{table}: committed rows were changed or removed; ledgers are append-only")

    missing = 0
    for d in store.query("SELECT * FROM documents"):
        path = store.root / d["archive_path"]
        if not path.exists():
            missing += 1
        elif hashlib.sha256(path.read_bytes()).hexdigest() != d["sha256"]:
            errors.append(f"{d['document_id']}: original file does not match its recorded hash")
    if missing:
        warnings.append(f"{missing} original files are not on this machine")

    for o in store.query("""
            SELECT o.*, d.source_url AS doc_url, d.publication_date AS doc_date,
                   v.unit AS dictionary_unit, v.min_value, v.max_value
            FROM observations o JOIN documents d USING (document_id)
            JOIN variables v USING (variable_id)"""):
        oid = o["observation_id"]
        if (o["source_url"], o["publication_date"]) != (o["doc_url"], o["doc_date"]):
            errors.append(f"{oid}: source URL or publication date differs from its document")
        try:
            expected = units.convert(o["value_original"], o["unit_original"], o["dictionary_unit"])
            if expected != o["value"] or o["unit"] != o["dictionary_unit"]:
                errors.append(f"{oid}: stored value does not follow from the original value and unit")
        except ValueError as e:
            errors.append(f"{oid}: {e}")
        low, high = o["min_value"], o["max_value"]
        if (low is not None and o["value"] < low) or (high is not None and o["value"] > high):
            warnings.append(f"{oid}: value {o['value']:f} is outside the expected range")
        if o["basis"] == "reported" and o["publication_date"] \
                and o["publication_date"].year < o["reporting_year"]:
            errors.append(f"{oid}: published before its reporting year, so it cannot be 'reported'")

    # Investments: the printed amount must be in the quotation (PDF text may break it up).
    for i in store.query("SELECT * FROM investments"):
        quote = _squash(i["quote_original"])
        for figure in ("amount_original", "shares_original", "price_original"):
            if _squash(i[figure] or "") not in quote:
                errors.append(f"{i['investment_id']}: the quotation does not contain {i[figure]}")
        if i["unit_original"] and units.parse_unit(i["unit_original"])[0] != i["currency"]:
            errors.append(f"{i['investment_id']}: {i['unit_original']} is not in {i['currency']}")

    # Payments by year are printed for all investors in a recipient, so they must add up to them.
    for g in store.query("""
            SELECT recipient, paid_by_year, max(currency) AS currency,
                   list(investment_id ORDER BY investment_id) AS ids,
                   list(amount_original) AS amounts, list(unit_original) AS units_original
            FROM investments WHERE paid_by_year IS NOT NULL GROUP BY ALL"""):
        total = sum(units.convert(a, u, g["currency"])
                    for a, u in zip(g["amounts"], g["units_original"], strict=True))
        by_year = sum(units.convert(v, f"million {g['currency']}", g["currency"])
                      for v in units.paid_by_year(g["paid_by_year"]).values())
        if total != by_year:
            errors.append(f"{', '.join(g['ids'])}: payments by year add up to {by_year}, not {total}")

    # Policy links: every investment or milestone named as evidence must exist.
    known = {r["id"] for r in store.query(
        "SELECT investment_id AS id FROM investments UNION SELECT milestone_id FROM milestones")}
    for link in store.query("SELECT * FROM policy_links"):
        cited = re.findall(r"\b[IM]\d{2,3}\b", link["evidence"] or "")
        for missing_id in sorted(set(cited) - known):
            errors.append(f"{link['link_id']}: evidence {missing_id} does not exist")
        if "confirmed" in (link["funding_grade"], link["outcome_grade"]) and not cited:
            errors.append(f"{link['link_id']}: graded confirmed without evidence")

    # The same fact from two sources, more than 5% apart.
    for r in store.query("""
            SELECT a.observation_id AS a, b.observation_id AS b,
                   abs(a.value - b.value) / greatest(abs(a.value), abs(b.value)) AS gap
            FROM current_observations a JOIN current_observations b
              ON a.variable_id = b.variable_id AND a.entity_id = b.entity_id
             AND a.counterparty_id IS NOT DISTINCT FROM b.counterparty_id
             AND a.product_code IS NOT DISTINCT FROM b.product_code
             AND a.period = b.period AND a.source_id < b.source_id
            WHERE a.value <> b.value"""):
        if r["gap"] > 0.05:
            warnings.append(f"{r['a']} and {r['b']}: sources differ by {r['gap']:.1%}")

    # Year-on-year changes above tenfold often mean a unit error. Small trade partners
    # vary this much naturally, so partners count only above 1% of the world total.
    for r in store.query("""
            SELECT a.observation_id AS a, b.observation_id AS b
            FROM current_observations a JOIN current_observations b
              ON a.source_id = b.source_id AND a.variable_id = b.variable_id
             AND a.entity_id = b.entity_id AND a.basis = b.basis
             AND a.counterparty_id IS NOT DISTINCT FROM b.counterparty_id
             AND a.product_code IS NOT DISTINCT FROM b.product_code
             AND b.reporting_year = a.reporting_year + 1
             AND substr(a.period, 5) = substr(b.period, 5)
            JOIN variables v ON v.variable_id = a.variable_id
            LEFT JOIN current_observations w
              ON w.source_id = a.source_id AND w.variable_id = a.variable_id
             AND w.entity_id = a.entity_id AND w.counterparty_id = 'WLD'
             AND w.product_code = a.product_code AND w.basis = a.basis
             AND w.period = CASE WHEN a.value > b.value THEN a.period ELSE b.period END
            WHERE v.measure_type <> 'ratio' AND a.value > 0 AND b.value > 0
              AND (b.value > 10 * a.value OR a.value > 10 * b.value)
              AND (w.value IS NULL OR greatest(a.value, b.value) >= 0.01 * w.value)"""):
        warnings.append(f"{r['a']} to {r['b']}: changes more than tenfold in one year")

    # Trade totals: partners against the world, and 6-digit codes against their heading.
    trade = """SELECT * FROM current_observations
               WHERE variable_id IN ('trade_import_value', 'trade_export_value')"""
    for r in store.query(f"""
            WITH t AS ({trade}),
            parts AS (
                SELECT source_id, variable_id, entity_id, product_code, period, 'partners' AS kind,
                       sum(value) AS total
                FROM t WHERE counterparty_id <> 'WLD' GROUP BY ALL HAVING count(*) > 5
                UNION ALL
                SELECT source_id, variable_id, entity_id, left(product_code, 4), period, 'subcodes',
                       sum(value)
                FROM t WHERE counterparty_id = 'WLD' AND length(product_code) = 6 GROUP BY ALL)
            SELECT p.*, w.value AS world FROM parts p JOIN t w
              USING (source_id, variable_id, entity_id, product_code, period)
            WHERE w.counterparty_id = 'WLD' AND abs(p.total - w.value) > 0.005 * w.value"""):
        warnings.append(f"{r['entity_id']} {r['variable_id']} {r['product_code']} {r['period']}: "
                        f"{r['kind']} add up to {r['total'] / r['world']:.1%} of the total")
    return errors, warnings
