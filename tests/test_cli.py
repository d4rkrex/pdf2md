"""Integration tests for pdf2md.cli — TASK-024.

Covers: Scenarios 001–003, 005, 006, 010, 013–015.
External conversion libraries are mocked.
"""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from pdf2md.cli import main


@pytest.fixture()
def _mock_converter(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Mock the converter module so no real PDF processing occurs."""
    mock = MagicMock(return_value="# Mocked markdown output\n")
    monkeypatch.setattr("pdf2md.cli.convert", mock)
    return mock


# ---------------------------------------------------------------------------
# Scenario 001: Convert PDF to stdout (basic fast mode)
# ---------------------------------------------------------------------------


class TestConvertToStdout:
    """Scenario 001: basic conversion to stdout."""

    def test_stdout_output(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        _mock_converter: MagicMock,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        main([str(valid_pdf_in_tmp)])
        captured = capsys.readouterr()
        assert "# Mocked markdown output" in captured.out
        assert captured.err == "" or "Error" not in captured.err

    def test_cache_entry_created(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        _mock_converter: MagicMock,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        main([str(valid_pdf_in_tmp)])
        # Cache directory should have at least one .md file
        md_files = list(cache_dir.glob("*.md"))
        assert len(md_files) >= 1


# ---------------------------------------------------------------------------
# Scenario 002: Convert PDF to output file
# ---------------------------------------------------------------------------


class TestConvertToFile:
    """Scenario 002: --output writes to a file, nothing to stdout."""

    def test_output_file_written(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        _mock_converter: MagicMock,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        out_file = tmp_path / "result.md"
        main([str(valid_pdf_in_tmp), "--output", str(out_file)])
        assert out_file.exists()
        assert "# Mocked markdown output" in out_file.read_text()
        # Nothing written to stdout
        captured = capsys.readouterr()
        assert captured.out == ""


# ---------------------------------------------------------------------------
# Scenario 003: Cache hit on second conversion
# ---------------------------------------------------------------------------


class TestCacheHit:
    """Scenario 003: second run returns cached content without converter call."""

    def test_second_run_hits_cache(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        _mock_converter: MagicMock,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        # First run — cache miss, converter called
        main([str(valid_pdf_in_tmp)])
        assert _mock_converter.call_count == 1

        # Reset stdout capture
        capsys.readouterr()

        # Second run — cache hit, converter NOT called again
        main([str(valid_pdf_in_tmp)])
        assert _mock_converter.call_count == 1  # no additional call

        captured = capsys.readouterr()
        assert "# Mocked markdown output" in captured.out


# ---------------------------------------------------------------------------
# Scenario 005: --force bypasses cache
# ---------------------------------------------------------------------------


class TestForceFlag:
    """Scenario 005: --force ignores cache and re-runs conversion."""

    def test_force_reconverts(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        _mock_converter: MagicMock,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        # First run
        main([str(valid_pdf_in_tmp)])
        assert _mock_converter.call_count == 1

        capsys.readouterr()

        # Second run with --force — converter IS called again
        main([str(valid_pdf_in_tmp), "--force"])
        assert _mock_converter.call_count == 2


# ---------------------------------------------------------------------------
# Scenario 006: --pages flag
# ---------------------------------------------------------------------------


class TestPagesFlag:
    """Scenario 006: --pages passes page range to converter."""

    def test_pages_forwarded_to_converter(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        _mock_converter: MagicMock,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        main([str(valid_pdf_in_tmp), "--pages", "1-3,5"])
        _mock_converter.assert_called_once()
        call_kwargs = _mock_converter.call_args
        # pages should be [1, 2, 3, 5]
        assert call_kwargs[1]["pages"] == [1, 2, 3, 5] or call_kwargs[0][2] == [
            1,
            2,
            3,
            5,
        ]


# ---------------------------------------------------------------------------
# Scenario 010: --quality high
# ---------------------------------------------------------------------------


class TestQualityFlag:
    """Scenario 010: --quality high dispatches to marker engine."""

    def test_quality_high_passed(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        _mock_converter: MagicMock,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        main([str(valid_pdf_in_tmp), "--quality", "high"])
        _mock_converter.assert_called_once()
        call_kwargs = _mock_converter.call_args
        assert call_kwargs[1]["quality"] == "high" or call_kwargs[0][1] == "high"


# ---------------------------------------------------------------------------
# Error exit codes: Scenarios 013, 014, 015
# ---------------------------------------------------------------------------


class TestErrorExitCodes:
    """Scenarios 013–015: non-zero exit codes for bad input."""

    def test_file_not_found_exits_nonzero(
        self, cache_dir: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Scenario 013: file not found."""
        with pytest.raises(SystemExit) as exc_info:
            main(["/tmp/absolutely_nonexistent_42.pdf"])
        assert exc_info.value.code != 0
        captured = capsys.readouterr()
        assert "not found" in captured.err.lower() or "error" in captured.err.lower()

    def test_corrupted_pdf_exits_nonzero(
        self, corrupt_pdf: Path, cache_dir: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Scenario 014: corrupted PDF."""
        with pytest.raises(SystemExit) as exc_info:
            main([str(corrupt_pdf)])
        assert exc_info.value.code != 0

    def test_unsupported_format_exits_nonzero(
        self, docx_file: Path, cache_dir: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Scenario 015: unsupported format (.docx)."""
        with pytest.raises(SystemExit) as exc_info:
            main([str(docx_file)])
        assert exc_info.value.code != 0


# ---------------------------------------------------------------------------
# VT-Spec SEC-005 / T-04: --output to existing file without --force
# ---------------------------------------------------------------------------


class TestOutputOverwriteProtection:
    """SEC-005 / T-04: refuse to overwrite existing file without --force."""

    def test_existing_output_without_force_exits(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        _mock_converter: MagicMock,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        existing = tmp_path / "existing.md"
        existing.write_text("original content")
        with pytest.raises(SystemExit) as exc_info:
            main([str(valid_pdf_in_tmp), "--output", str(existing)])
        assert exc_info.value.code != 0
        # File should not be overwritten
        assert existing.read_text() == "original content"

    def test_existing_output_with_force_succeeds(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        _mock_converter: MagicMock,
        tmp_path: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        existing = tmp_path / "existing.md"
        existing.write_text("original content")
        main([str(valid_pdf_in_tmp), "--output", str(existing), "--force"])
        assert "# Mocked markdown output" in existing.read_text()


# ---------------------------------------------------------------------------
# --verbose flag (SEC-006 / R-01)
# ---------------------------------------------------------------------------


class TestVerboseFlag:
    """SEC-006 / R-01: --verbose enables structured logging to stderr."""

    def test_verbose_logs_to_stderr(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        _mock_converter: MagicMock,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        main([str(valid_pdf_in_tmp), "--verbose"])
        captured = capsys.readouterr()
        # Verbose mode should produce log output on stderr
        assert len(captured.err) > 0
