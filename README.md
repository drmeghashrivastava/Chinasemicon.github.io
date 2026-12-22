# China semiconductor industry database, 2014–2026

A research database in which every figure can be traced to its original source.

- Website: `docs/`, built with `csemi site`
- Data: `data/tables/` (CSV)
- Research rules, data standards and commands: [CLAUDE.md](CLAUDE.md)
- Table definitions: `src/chinasemicon/sql/schema.sql`

## Installation

Requires Python 3.12 or later, [uv](https://docs.astral.sh/uv/), and Tesseract with Simplified Chinese (`tesseract-ocr-chi-sim`) for scanned documents.

```bash
uv venv
uv pip install -r requirements.lock
uv pip install --no-deps -e .
.venv/bin/csemi audit
```

Original source files are not included because they may be copyrighted. `documents.csv` records the URL and SHA-256 hash of each one.
