"""Checks on the whole database. Errors break research integrity; warnings need review."""

import hashlib
import subprocess
from pathlib import Path

from . import units
from .store import LEDGER_TABLES, Store


def _committed(root: Path, table: str) -> bytes:
    """The last committed version of a table, or nothing if it was never committed."""
    result = subprocess.run(["git", "show", f"HEAD:data/tables/{table}.csv"],
                            cwd=root, capture_output=True)
    return result.stdout if result.returncode == 0 else b""


def audit(store: Store) -> tuple[list[str], list[str]]:
    """Return (errors, warnings). Schema constraints were already checked on loading."""
    errors: list[str] = []
    warnings: list[str] = []

    for table in LEDGER_TABLES:
        path = store.csv_path(table)
        if not (path.read_bytes() if path.exists() else b"").startswith(_committed(store.root, table)):
            errors.append(f"{table}: committed rows were changed or removed; ledgers are append-only")

    for d in store.query("SELECT * FROM documents"):
        path = store.root / d["archive_path"]
        if not path.exists():
            warnings.append(f"{d['document_id']}: original file is not on this machine")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != d["sha256"]:
            errors.append(f"{d['document_id']}: original file does not match its recorded hash")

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

    # Year-on-year changes above tenfold often mean a unit error.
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
            WHERE v.measure_type <> 'ratio' AND a.value > 0 AND b.value > 0
              AND (b.value > 10 * a.value OR a.value > 10 * b.value)"""):
        warnings.append(f"{r['a']} to {r['b']}: changes more than tenfold in one year")
    return errors, warnings
