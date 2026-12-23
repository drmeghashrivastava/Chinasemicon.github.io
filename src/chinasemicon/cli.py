"""Command line interface: ``csemi --help``."""

import argparse
import csv
import json
import mimetypes
import sys
from datetime import date
from pathlib import Path

from . import http, pdf, pipeline, site
from .audit import audit
from .extractors import comtrade, worldbank
from .store import Store, find_root, open_store

# The spreadsheet carries every field needed to trace a number to its source.
EXPORT_SQL = """
SELECT c.*, v.name_en AS variable_name, e.name_en AS entity_name, s.name_en AS source_name,
       d.title_original AS document_title
FROM {view} c JOIN variables v USING (variable_id) JOIN entities e USING (entity_id)
JOIN sources s USING (source_id) JOIN documents d USING (document_id)
ORDER BY variable_id, entity_id, counterparty_id, product_code, period
"""


def _read_records(path: Path) -> list[dict]:
    if path.suffix == ".json":
        return json.loads(path.read_text("utf-8"))
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _archived(store: Store, document_id: str) -> Path:
    found = store.query("SELECT archive_path FROM documents WHERE document_id = ?", [document_id])
    if not found:
        raise ValueError(f"unknown document: {document_id}")
    path = store.root / found[0]["archive_path"]
    if not path.exists():
        raise ValueError(f"{path} is not on this machine; fetch the document again")
    return path


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="csemi", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    def command(name: str, help: str, *, operator: bool = False) -> argparse.ArgumentParser:
        p = sub.add_parser(name, help=help)
        if operator:
            p.add_argument("--operator", required=True, help="who is doing this, e.g. trade-analyst")
        return p

    for name, help in [("fetch", "download, archive and register a document"),
                       ("add-file", "register a file you already have")]:
        p = command(name, help, operator=True)
        p.add_argument("source_id")
        p.add_argument("url", help="original public URL")
        if name == "add-file":
            p.add_argument("file", type=Path)
        p.add_argument("--title", required=True, help="title in the original language")
        when = p.add_mutually_exclusive_group(required=True)
        when.add_argument("--published", type=date.fromisoformat, metavar="YYYY-MM-DD")
        when.add_argument("--no-date", action="store_true", help="the source states no date")

    p = command("ingest", "add records (CSV or JSON) from a registered document", operator=True)
    p.add_argument("document_id")
    p.add_argument("records", type=Path)
    p.add_argument("--revise", metavar="REASON", help="supersede conflicting earlier values")

    p = command("comtrade", "collect annual trade from UN Comtrade", operator=True)
    p.add_argument("codes", help="'all', 'subheadings', or HS codes separated by commas")
    p.add_argument("years", help="a year or a range, e.g. 2014-2025")
    p.add_argument("--flow", choices=["M", "X", "M,X"], default="M", help="M imports, X exports")
    p.add_argument("--reporter", default="156", help="UN codes separated by commas (156 is China)")
    p.add_argument("--partner", default="0", help="UN code, 0 for the world, or 'all'")
    p.add_argument("--revise", metavar="REASON")

    p = command("worldbank", "collect a World Bank indicator", operator=True)
    p.add_argument("indicator", choices=sorted(worldbank.INDICATORS))
    p.add_argument("start", type=int)
    p.add_argument("end", type=int)
    p.add_argument("--country", default="CHN", help="ISO3 code (default: CHN)")
    p.add_argument("--revise", metavar="REASON")

    p = command("pdf-find", "find a phrase in an archived PDF")
    p.add_argument("document_id")
    p.add_argument("phrase")
    p = command("pdf-page", "print the text or tables of one PDF page")
    p.add_argument("document_id")
    p.add_argument("page", type=int)
    how = p.add_mutually_exclusive_group()
    how.add_argument("--ocr", action="store_true")
    how.add_argument("--tables", action="store_true")

    p = command("verify", "record a verification result")
    p.add_argument("observation_id")
    p.add_argument("status", choices=["source_checked", "corroborated", "flagged", "rejected"])
    p.add_argument("--checker", required=True)
    p.add_argument("--note", required=True)
    p.add_argument("--evidence", metavar="OBSERVATION_ID")

    p = command("verify-batch", "record results from a CSV file")
    p.add_argument("file", type=Path,
                   help="columns: observation_id, status, note, evidence_observation_id")
    p.add_argument("--checker", required=True)

    command("audit", "check the whole database; exits 1 on errors")
    command("status", "count records by source and verification status")
    p = command("sql", "run a read-only query")
    p.add_argument("query")
    p = command("site", "build the website in docs/ from verified records")
    p.add_argument("--preview", action="store_true",
                   help="include unverified records; the page is marked as a preview")
    p = command("build", "write data/chinasemicon.duckdb for analysis")
    p = command("export", "write an Excel workbook of observations")
    p.add_argument("file", type=Path)
    p.add_argument("--all", action="store_true", help="include unverified and flagged records")
    return parser


def _run(args: argparse.Namespace, store: Store) -> int:
    match args.command:
        case "fetch" | "add-file":
            if args.command == "fetch":
                response = http.get(args.url)
                content = response.content
                media_type = response.headers.get("content-type", "application/octet-stream")
            else:
                content = args.file.read_bytes()
                media_type = mimetypes.guess_type(args.file.name)[0] or "application/octet-stream"
            run_id = pipeline.start_run(store, args.command, args.operator, url=args.url)
            print(pipeline.add_document(
                store, run_id, source_id=args.source_id, url=args.url, title=args.title,
                content=content, media_type=media_type, publication_date=args.published))
        case "ingest":
            records = _read_records(args.records)
            run_id = pipeline.start_run(store, "ingest", args.operator,
                                        document_id=args.document_id, records=len(records))
            print(pipeline.add_observations(store, run_id, args.document_id, records, args.revise))
        case "worldbank":
            print(worldbank.collect(store, args.operator, indicator=args.indicator,
                                    start=args.start, end=args.end, country=args.country,
                                    revise_reason=args.revise))
        case "pdf-find":
            path = _archived(store, args.document_id)
            for page, line in pdf.find(path, args.phrase):
                print(f"p.{page}\t{line}")
            if scanned := pdf.pages_without_text(path):
                print(f"pages without text, try --ocr: {scanned}", file=sys.stderr)
        case "pdf-page":
            path = _archived(store, args.document_id)
            if args.tables:
                print(json.dumps(pdf.tables(path, args.page), ensure_ascii=False, indent=1))
            else:
                print(pdf.page_text(path, args.page, ocr=args.ocr))
        case "verify":
            pipeline.verify(store, args.checker, [{
                "observation_id": args.observation_id, "status": args.status, "note": args.note,
                "evidence_observation_id": args.evidence}])
        case "verify-batch":
            print(pipeline.verify(store, args.checker, _read_records(args.file)), "results recorded")
        case "audit":
            errors, warnings = audit(store)
            for kind, items in [("ERROR", errors), ("warning", warnings)]:
                for item in items:
                    print(f"{kind}: {item}")
            print(f"{len(errors)} errors, {len(warnings)} warnings")
            return 1 if errors else 0
        case "status":
            for row in store.query(
                    "SELECT source_id, verification_status, count(*) AS n "
                    "FROM current_observations GROUP BY ALL ORDER BY ALL"):
                print(f"{row['source_id']}\t{row['verification_status']}\t{row['n']}")
        case "sql":
            # Runs on the in-memory copy, so it cannot change the CSV files.
            rows = store.query(args.query)
            if rows:  # Not via pandas, which would show decimals as rounded floats.
                writer = csv.DictWriter(sys.stdout, rows[0].keys(), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
        case "site":
            print(site.build(store, preview=args.preview))
        case "build":
            target = store.root / "data" / "chinasemicon.duckdb"
            target.unlink(missing_ok=True)
            Store(store.root, str(target)).con.close()
            print(target)
        case "export":
            view = "current_observations" if args.all else "publishable_observations"
            frame = store.con.execute(EXPORT_SQL.format(view=view)).df()
            args.file.parent.mkdir(parents=True, exist_ok=True)
            frame.to_excel(args.file, index=False, sheet_name="observations", freeze_panes=(1, 1))
            print(f"{len(frame)} observations written to {args.file}")
    return 0


def _comtrade(args: argparse.Namespace, root: Path) -> int:
    """Runs outside the store lock, which is taken only to save each response."""
    first, _, last = args.years.partition("-")
    for reporter in map(int, args.reporter.split(",")):
        released = comtrade.release_dates(reporter)
        for year in range(int(first), int(last or first) + 1):
            if year not in released:
                print(f"reporter {reporter}, {year}: no data released", flush=True)
                continue
            for result in comtrade.collect(
                    root, args.operator, codes=comtrade.select_codes(root, args.codes, year),
                    year=year, flows=args.flow, reporter=reporter,
                    partner=None if args.partner == "all" else int(args.partner),
                    released=released[year], revise_reason=args.revise):
                print(f"reporter {reporter}, {year}: {result}", flush=True)
    return 0


def main() -> int:
    args = _parser().parse_args()
    try:
        if args.command == "comtrade":
            return _comtrade(args, find_root())
        with open_store(find_root()) as store:
            return _run(args, store)
    except BrokenPipeError:  # e.g. `csemi pdf-find ... | head`
        sys.stderr.close()
        return 1
    except Exception as e:
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
