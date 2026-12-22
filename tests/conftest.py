import shutil
from datetime import date
from pathlib import Path

import pytest

from chinasemicon import pipeline
from chinasemicon.store import REFERENCE_TABLES, open_store

ROOT = Path(__file__).parents[1]


@pytest.fixture
def root(tmp_path):
    """An empty project with the real reference tables."""
    (tmp_path / "data" / "tables").mkdir(parents=True)
    for table in REFERENCE_TABLES:
        shutil.copy(ROOT / "data" / "tables" / f"{table}.csv", tmp_path / "data" / "tables")
    return tmp_path


@pytest.fixture
def record():
    return {"variable_id": "revenue", "entity_id": "CO_NAURA", "period": "2023",
            "basis": "reported", "value_original": "1,234.5", "unit_original": "万元",
            "text_original": "营业收入（万元） 1,234.5", "locator": "p.8, table 1",
            "extraction_method": "pdf_table"}


@pytest.fixture
def add(root):
    """Add records from a document and return the counts."""
    def _add(records, source="cninfo", published=date(2024, 4, 30), content=b"report", reason=None):
        with open_store(root) as store:
            run = pipeline.start_run(store, "test", "extractor-agent")
            doc = pipeline.add_document(
                store, run, source_id=source, url=f"https://example.org/{source}", title="年度报告",
                content=content, media_type="application/pdf", publication_date=published)
            return pipeline.add_observations(store, run, doc, records, reason)
    return _add
