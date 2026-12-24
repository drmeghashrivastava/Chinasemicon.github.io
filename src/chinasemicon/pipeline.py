"""Provenance pipeline: run -> archived document -> observations -> verification."""

import hashlib
import json
import mimetypes
import secrets
from datetime import UTC, date, datetime
from decimal import Decimal

from . import __version__, units
from .store import Store

# Fields that identify "the same fact from the same source".
KEY = ["variable_id", "entity_id", "counterparty_id", "hs_edition", "product_code",
       "period", "basis"]
RECORD_FIELDS = {*KEY, "value_original", "unit_original", "text_original", "locator",
                 "extraction_method", "notes"}


def now() -> str:
    return datetime.now(UTC).replace(tzinfo=None).isoformat(timespec="microseconds")


def new_id(prefix: str) -> str:
    return f"{prefix}{datetime.now(UTC):%Y%m%dT%H%M%S}-{secrets.token_hex(6)}"


def start_run(store: Store, extractor: str, operator: str, **parameters) -> str:
    run_id = new_id("R")
    store.insert("runs", {
        "run_id": run_id, "started_at": now(), "extractor": extractor,
        "code_version": __version__, "operator": operator,
        "parameters": json.dumps(parameters, ensure_ascii=False, sort_keys=True)})
    return run_id


def add_document(store: Store, run_id: str, *, source_id: str, url: str, title: str,
                 content: bytes, media_type: str, publication_date: date | None) -> str:
    """Archive the original bytes and register them. Identical content is stored once."""
    if not content:
        raise ValueError(f"empty document: {url}")
    if publication_date and publication_date > datetime.now(UTC).date():
        raise ValueError(f"publication date is in the future: {publication_date}")
    digest = hashlib.sha256(content).hexdigest()
    document_id = "D" + hashlib.sha256(f"{source_id}|{url}|{digest}".encode()).hexdigest()[:20]
    known = store.query("SELECT * FROM documents WHERE document_id = ?", [document_id])
    if known and known[0]["publication_date"] != publication_date:
        raise ValueError(
            f"{document_id} is already registered with publication date "
            f"{known[0]['publication_date']}, not {publication_date}")
    media_type = media_type.split(";")[0].strip().lower()
    suffix = mimetypes.guess_extension(media_type) or ".bin"
    relative = f"data/raw/{source_id}/{digest[:20]}{suffix}"
    if known:
        relative = known[0]["archive_path"]
    path = store.root / relative
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    if not known:
        store.insert("documents", {
            "document_id": document_id, "source_id": source_id, "run_id": run_id,
            "source_url": url, "title_original": title, "publication_date": publication_date,
            "publication_date_status": "stated" if publication_date else "not_stated",
            "retrieved_at": now(), "sha256": digest, "media_type": media_type,
            "size_bytes": len(content), "archive_path": relative})
    return document_id


def add_observations(store: Store, run_id: str, document_id: str, records: list[dict],
                     revise_reason: str | None = None) -> dict[str, int]:
    """Validate and add records from one document.

    A record repeating a known value from the same source is skipped, unless
    ``revise_reason`` is given and its locator or notes differ. A different
    value is an error unless ``revise_reason`` is given; then the new observation
    supersedes the old one, which stays in the ledger. The same applies when an API
    cell already recorded is now assigned to a different entity, product or basis.
    """
    found = store.query("SELECT * FROM documents WHERE document_id = ?", [document_id])
    if not found:
        raise ValueError(f"unknown document: {document_id}")
    document = found[0]
    operator = store.query("SELECT operator FROM runs WHERE run_id = ?", [run_id])[0]["operator"]
    dictionary = {v["variable_id"]: v["unit"] for v in store.query("SELECT * FROM variables")}
    columns = ", ".join(KEY)
    known, api_cells = {}, {}
    for row in store.query(
            f"SELECT observation_id, value, locator, notes, extraction_method, {columns} "
            "FROM current_observations WHERE source_id = ?", [document["source_id"]]):
        known[tuple(row[k] for k in KEY)] = (row["observation_id"], row["value"],
                                             row["locator"], row["notes"])
        if row["extraction_method"] == "api":
            api_cells[_cell(row)] = (row["observation_id"], row["value"])

    observations: list[dict] = []
    revisions: list[dict] = []
    unchanged = 0
    for number, raw in enumerate(records, 1):
        try:
            observation = _prepare(run_id, document, dictionary, raw)
            key = tuple(observation.get(k) for k in KEY)
            value = Decimal(observation["value"])
            old = known.get(key)
            described = (observation.get("locator"), observation.get("notes") or None)
            if old and old[1] == value and not (revise_reason and old[2:] != described):
                unchanged += 1
                continue
            if not old and observation["extraction_method"] == "api":
                old = api_cells.get(_cell(observation))
            if old and not revise_reason:
                raise ValueError(f"conflicts with {old[0]} ({old[1]:f} recorded, {value:f} now); "
                                 "give a revision reason to supersede it")
        except ValueError as e:
            raise ValueError(f"record {number}: {e}") from e
        known[key] = (observation["observation_id"], value, *described)
        observations.append(observation)
        if old:
            revisions.append({
                "revision_id": new_id("X"), "old_observation_id": old[0],
                "new_observation_id": observation["observation_id"], "reason": revise_reason,
                "operator": operator, "revised_at": now()})
    store.insert("observations", *observations)
    store.insert("revisions", *revisions)
    return {"added": len(observations) - len(revisions), "unchanged": unchanged,
            "revised": len(revisions)}


def _cell(record: dict) -> tuple[str, str, str]:
    """Where an API value was read from; unlike page references, this is unique."""
    return record["variable_id"], record["period"], record["locator"]


def _prepare(run_id: str, document: dict, dictionary: dict[str, str], raw: dict) -> dict:
    """Check one record and complete it with its converted value and provenance."""
    record = {k: v for k, v in raw.items() if v not in (None, "")}
    if unknown := set(record) - RECORD_FIELDS:
        raise ValueError(f"unknown fields {sorted(unknown)}")
    if missing := {"variable_id", "entity_id", "period", "basis", "value_original",
                   "unit_original", "locator", "extraction_method"} - set(record):
        raise ValueError(f"missing fields {sorted(missing)}")
    if record["variable_id"] not in dictionary:
        raise ValueError(f"{record['variable_id']!r} is not in the data dictionary")
    unit = dictionary[record["variable_id"]]
    value = units.convert(record["value_original"], record["unit_original"], unit)
    if value != value.quantize(Decimal("1e-9")):
        raise ValueError(f"{value} has more than 9 decimal places")
    if "text_original" in record:
        printed = units.normalise(record["value_original"])
        if printed not in units.normalise(record["text_original"]):
            raise ValueError(f"value {printed!r} does not appear in text_original")
    return {**record, "observation_id": new_id("O"), "document_id": document["document_id"],
            "run_id": run_id, "reporting_year": record["period"][:4],
            "value": f"{value:f}", "unit": unit,
            "source_url": document["source_url"],
            "publication_date": document["publication_date"],
            "publication_date_status": document["publication_date_status"], "created_at": now()}


def verify(store: Store, checker: str, results: list[dict]) -> int:
    """Record verification results. They never change the observations themselves.

    Each result has observation_id, status, note and, for corroboration,
    evidence_observation_id.
    """
    current = {o["observation_id"]: o for o in store.query(
        "SELECT c.*, r.operator FROM current_observations c JOIN runs r USING (run_id)")}

    def lookup(oid: str) -> dict:
        if oid not in current:
            raise ValueError(f"unknown or superseded observation: {oid}")
        return current[oid]

    rows = []
    for result in results:
        oid, status = result["observation_id"], result["status"]
        observation = lookup(oid)
        evidence_id = result.get("evidence_observation_id") or None
        if status in ("source_checked", "corroborated") and checker == observation["operator"]:
            raise ValueError(f"{checker!r} extracted {oid} and cannot also approve it")
        if status == "corroborated":
            if not evidence_id:
                raise ValueError(f"{oid}: corroboration needs an evidence observation")
            evidence = lookup(evidence_id)
            if evidence["source_id"] == observation["source_id"]:
                raise ValueError(f"{oid}: corroboration needs an observation from a different source")
            fields = ["variable_id", "entity_id", "counterparty_id", "product_code", "period"]
            if differing := [f for f in fields if evidence[f] != observation[f]]:
                raise ValueError(f"{oid}: evidence measures something else: {differing} differ")
        rows.append({
            "verification_id": new_id("V"), "observation_id": oid, "status": status,
            "checker": checker, "evidence_observation_id": evidence_id, "note": result["note"],
            "checked_at": now()})
    store.insert("verifications", *rows)
    return len(rows)
