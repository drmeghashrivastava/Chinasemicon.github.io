"""Find and read passages in archived PDFs, with OCR for scanned Chinese pages."""

import re
import subprocess
from pathlib import Path

import pdfplumber
import pymupdf

from .units import normalise


def page_text(path: Path, page: int, *, ocr: bool = False) -> str:
    """Text of one page (numbered from 1), by text layer or Tesseract."""
    with pymupdf.open(path) as doc:
        if not 1 <= page <= doc.page_count:
            raise ValueError(f"page {page} is outside 1-{doc.page_count}")
        if not ocr:
            return doc[page - 1].get_text(sort=True)
        image = doc[page - 1].get_pixmap(dpi=300).tobytes("png")
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "chi_sim+eng", "--psm", "6"],
        input=image, capture_output=True, check=True)
    return result.stdout.decode("utf-8")


def find(path: Path, phrase: str) -> list[tuple[int, str]]:
    """Return (page, line) for each line containing the phrase, ignoring spaces and width."""
    def squash(s: str) -> str:
        return re.sub(r"\s+", "", normalise(s))

    hits = []
    with pymupdf.open(path) as doc:
        for number, page in enumerate(doc, 1):
            for line in page.get_text(sort=True).splitlines():
                if squash(phrase) in squash(line):
                    hits.append((number, line.strip()))
    return hits


def pages_without_text(path: Path) -> list[int]:
    """Pages with almost no text layer, which probably need OCR."""
    with pymupdf.open(path) as doc:
        return [n for n, page in enumerate(doc, 1) if len(page.get_text().strip()) < 20]


def tables(path: Path, page: int) -> list[list[list[str | None]]]:
    with pdfplumber.open(path) as doc:
        return doc.pages[page - 1].extract_tables()
