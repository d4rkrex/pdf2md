"""Unit tests for pdf2md.core.validator — TASK-020.

Covers: REQ-010 (file not found), REQ-011 (corrupted PDF),
        REQ-012 (unsupported format), SEC-007/D-01 (file size limit).
"""

from pathlib import Path

import pytest

from pdf2md.core.validator import DEFAULT_MAX_SIZE, validate_input


class TestFileNotFound:
    """Scenario 013: Error — file not found."""

    def test_nonexistent_path_raises(self) -> None:
        with pytest.raises(FileNotFoundError, match="not found"):
            validate_input("/tmp/absolutely_nonexistent_42.pdf")

    def test_directory_is_not_a_file(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError, match="not found"):
            validate_input(str(tmp_path))


class TestUnsupportedFormat:
    """Scenario 015: Error — unsupported file format (.docx, .txt, etc.)."""

    def test_docx_raises(self, docx_file: Path) -> None:
        with pytest.raises(ValueError, match="Unsupported file format"):
            validate_input(str(docx_file))

    def test_txt_extension_raises(self, tmp_path: Path) -> None:
        txt = tmp_path / "notes.txt"
        txt.write_text("hello")
        with pytest.raises(ValueError, match="Unsupported file format"):
            validate_input(str(txt))

    def test_no_extension_raises(self, tmp_path: Path) -> None:
        noext = tmp_path / "noext"
        noext.write_text("data")
        with pytest.raises(ValueError, match="Unsupported file format"):
            validate_input(str(noext))


class TestFileSizeLimit:
    """SEC-007 / D-01: Reject files exceeding --max-size before parsing."""

    def test_oversized_file_raises(self, tmp_path: Path) -> None:
        big = tmp_path / "big.pdf"
        big.write_bytes(b"%PDF" + b"\x00" * 200)
        # Set a tiny max_size so the file exceeds it
        with pytest.raises(ValueError, match="exceeds maximum allowed size"):
            validate_input(str(big), max_size=100)

    def test_file_at_exact_limit_passes(self, tmp_path: Path) -> None:
        # File of exactly max_size bytes should pass the size check
        # (but will fail magic-bytes check with our content)
        pdf = tmp_path / "exact.pdf"
        content = b"%PDF" + b"\x00" * 96  # total 100 bytes
        pdf.write_bytes(content)
        # Should not raise for size — magic bytes pass because header is %PDF
        validate_input(str(pdf), max_size=100)

    def test_default_max_size_is_500mb(self) -> None:
        assert DEFAULT_MAX_SIZE == 500 * 1024 * 1024


class TestCorruptedPDF:
    """Scenario 014: Error — corrupted / invalid PDF."""

    def test_corrupt_pdf_raises(self, corrupt_pdf: Path) -> None:
        """File exists and has .pdf extension but missing %PDF header."""
        with pytest.raises(ValueError, match="does not appear to be a valid PDF"):
            validate_input(str(corrupt_pdf))

    def test_empty_pdf_file_raises(self, tmp_path: Path) -> None:
        empty = tmp_path / "empty.pdf"
        empty.write_bytes(b"")
        with pytest.raises(ValueError, match="does not appear to be a valid PDF"):
            validate_input(str(empty))


class TestValidPDF:
    """Happy path: a well-formed PDF passes validation."""

    def test_valid_pdf_passes(self, valid_pdf_in_tmp: Path) -> None:
        # Should not raise
        validate_input(str(valid_pdf_in_tmp))

    def test_valid_sample_fixture_passes(self, sample_pdf: Path) -> None:
        validate_input(str(sample_pdf))
