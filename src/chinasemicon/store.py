"""The database: CSV tables in git, loaded into DuckDB so constraints are enforced.

``data/tables/*.csv`` is the record of truth. Each write loads every table into an
in-memory DuckDB database, inserts the new rows there, and saves the CSV files only
if all constraints hold. Ledger tables are append-only.
"""

import csv
import fcntl
import os
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.resources import files
from pathlib import Path

import duckdb
import pyarrow as pa

REFERENCE_TABLES = ["sources", "variables", "entities", "hs_codes", "hs_concordance"]
LEDGER_TABLES = ["runs", "documents", "observations", "revisions", "verifications"]
# Edited by hand like the reference tables, but their rows cite documents, so they load last.
CHECKED_TABLES = ["policy_events", "substitution_barriers", "policies", "investments", "milestones",
                  "policy_links", "findings", "impact_records", "chip_evidence",
                  "case_records"]
TABLES = [*REFERENCE_TABLES, *LEDGER_TABLES, *CHECKED_TABLES]


def find_root() -> Path:
    """Locate the project: $CSEMI_ROOT, or the nearest parent holding data/tables."""
    if env := os.environ.get("CSEMI_ROOT"):
        return Path(env)
    for path in [Path.cwd(), *Path.cwd().parents]:
        if (path / "data" / "tables").is_dir():
            return path
    raise FileNotFoundError("run inside the project, or set CSEMI_ROOT")


class Store:
    def __init__(self, root: Path, database: str = ":memory:"):
        self.root = root
        self.con = duckdb.connect(database)
        self._staged: dict[str, list[dict]] = {}
        self.con.execute(files("chinasemicon").joinpath("sql/schema.sql").read_text("utf-8"))
        for table in TABLES:
            self._load(table)

    def csv_path(self, table: str) -> Path:
        return self.root / "data" / "tables" / f"{table}.csv"

    def columns(self, table: str) -> list[str]:
        # Not DESCRIBE: "DESCRIBE variables" is a separate DuckDB command.
        return [r[0] for r in self.con.execute(
            "SELECT column_name FROM duckdb_columns() WHERE table_name = ? ORDER BY column_index",
            [table]).fetchall()]

    def _load(self, table: str) -> None:
        path = self.csv_path(table)
        if not path.exists():
            return
        columns = self.columns(table)
        with path.open(encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            header = next(reader, None)
            if header != columns:
                raise ValueError(f"{path.name}: header must be {','.join(columns)}")
            rows = []
            for row in reader:
                if len(row) != len(columns):
                    raise ValueError(f"{path.name} line {reader.line_num}: wrong number of fields")
                rows.append([cell or None for cell in row])
        try:
            self._insert_text(table, columns, rows)
        except duckdb.Error as e:
            raise ValueError(f"{path.name}: {e}") from e

    def _insert_text(self, table: str, columns: list[str], rows: list[list[str | None]]) -> None:
        if not rows:
            return
        batch = pa.table([pa.array(c, pa.string()) for c in zip(*rows, strict=True)], columns)
        self.con.register("batch", batch)
        try:
            self.con.execute(f"INSERT INTO {table} SELECT * FROM batch")
        finally:
            self.con.unregister("batch")

    def query(self, sql: str, params: list | None = None) -> list[dict]:
        cur = self.con.execute(sql, params or [])
        names = [d[0] for d in cur.description]
        return [dict(zip(names, row, strict=True)) for row in cur.fetchall()]

    def insert(self, table: str, *rows: dict) -> None:
        """Insert ledger rows, all or none, and stage them for saving."""
        if table not in LEDGER_TABLES:
            raise ValueError(f"{table} is not a ledger; edit its CSV file")
        columns = self.columns(table)
        for row in rows:
            if unknown := set(row) - set(columns):
                raise ValueError(f"unknown {table} fields: {sorted(unknown)}")
        try:
            self._insert_text(table, columns, [
                [None if row.get(c) is None else str(row[c]) for c in columns] for row in rows])
        except duckdb.Error as e:
            raise ValueError(f"{table}: {e}") from e
        self._staged.setdefault(table, []).extend(rows)

    def save(self) -> None:
        """Append staged rows to the CSV files, parents before children."""
        for table in LEDGER_TABLES:
            rows = self._staged.pop(table, [])
            if not rows:
                continue
            path, columns = self.csv_path(table), self.columns(table)
            old = path.read_bytes() if path.exists() else b""
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(old)
            with tmp.open("a", encoding="utf-8", newline="") as f:
                writer = csv.writer(f, lineterminator="\n")
                if not old:
                    writer.writerow(columns)
                writer.writerows(
                    ["" if row.get(c) is None else str(row[c]) for c in columns] for row in rows)
            tmp.replace(path)


@contextmanager
def open_store(root: Path) -> Iterator[Store]:
    """Open the store under an exclusive lock, so parallel agents cannot interleave.

    New rows are saved only if the block finishes without an exception.
    """
    with (root / "data" / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        store = Store(root)
        try:
            yield store
            store.save()
        finally:
            store.con.close()
