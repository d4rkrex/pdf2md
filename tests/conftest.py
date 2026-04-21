"""Shared pytest fixtures for pdf2md tests."""

import os
from pathlib import Path

import pytest

# Absolute path to the fixtures directory
FIXTURES_DIR = Path(__file__).parent / "fixtures"

# Minimal valid PDF bytes — starts with %PDF magic
MINIMAL_PDF_BYTES = (
    b"%PDF-1.4\n"
    b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]"
    b"/Parent 2 0 R/Resources<<>>>>endobj\n"
    b"xref\n0 4\n"
    b"0000000000 65535 f \n"
    b"0000000009 00000 n \n"
    b"0000000058 00000 n \n"
    b"0000000115 00000 n \n"
    b"trailer<</Size 4/Root 1 0 R>>\n"
    b"startxref\n190\n%%EOF"
)


@pytest.fixture()
def sample_pdf() -> Path:
    """Return the path to the valid sample PDF fixture."""
    return FIXTURES_DIR / "sample.pdf"


@pytest.fixture()
def corrupt_pdf() -> Path:
    """Return the path to the corrupted PDF fixture."""
    return FIXTURES_DIR / "corrupt.pdf"


@pytest.fixture()
def docx_file() -> Path:
    """Return the path to the .docx fixture (unsupported format)."""
    return FIXTURES_DIR / "document.docx"


@pytest.fixture()
def valid_pdf_in_tmp(tmp_path: Path) -> Path:
    """Create a valid PDF in a temporary directory and return its path."""
    pdf_path = tmp_path / "test.pdf"
    pdf_path.write_bytes(MINIMAL_PDF_BYTES)
    return pdf_path


@pytest.fixture()
def cache_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Monkeypatch the cache module to use a temporary directory.

    Returns the tmp_path-based cache root for assertions.
    """
    cache_root = tmp_path / "cache" / "pdf2md"
    monkeypatch.setattr("pdf2md.core.cache._CACHE_DIR", cache_root)
    return cache_root
