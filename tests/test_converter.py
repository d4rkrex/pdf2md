"""Unit tests for pdf2md.core.converter — TASK-023.

All external dependencies (pymupdf4llm, marker) are MOCKED.
Covers: REQ-001/008/009, Scenarios 010/012.
"""

import sys
import types
from unittest.mock import MagicMock, patch

import pytest

from pdf2md.core.converter import convert, convert_fast, convert_high


# ---------------------------------------------------------------------------
# convert_fast — uses pymupdf4llm
# ---------------------------------------------------------------------------


class TestConvertFast:
    """REQ-001/008, Scenario 012: fast mode uses pymupdf4llm.to_markdown."""

    def test_calls_pymupdf4llm(self) -> None:
        mock_mod = MagicMock()
        mock_mod.to_markdown.return_value = "# Fast output"
        with patch.dict(sys.modules, {"pymupdf4llm": mock_mod}):
            result = convert_fast("/tmp/test.pdf")
        mock_mod.to_markdown.assert_called_once_with("/tmp/test.pdf", pages=None)
        assert result == "# Fast output"

    def test_passes_zero_based_pages(self) -> None:
        """pymupdf4llm expects 0-based page indices."""
        mock_mod = MagicMock()
        mock_mod.to_markdown.return_value = "page output"
        with patch.dict(sys.modules, {"pymupdf4llm": mock_mod}):
            convert_fast("/tmp/test.pdf", pages=[1, 3, 5])
        mock_mod.to_markdown.assert_called_once_with(
            "/tmp/test.pdf", pages=[0, 2, 4]
        )


# ---------------------------------------------------------------------------
# convert_high — uses marker
# ---------------------------------------------------------------------------


class TestConvertHigh:
    """REQ-009, Scenario 010: high-quality mode uses marker library import."""

    def test_calls_marker_library(self) -> None:
        """VT-Spec SEC-004 / T-03/E-02: marker invoked as Python import, not shell."""
        # Set up mock marker modules
        mock_rendered = MagicMock()
        mock_rendered.markdown = "# High-quality output"
        mock_rendered.children = []

        mock_converter_instance = MagicMock(return_value=mock_rendered)
        mock_pdf_converter_cls = MagicMock(return_value=mock_converter_instance)
        mock_create_model_dict = MagicMock(return_value={"model": "mock"})

        mock_converters_pdf = types.ModuleType("marker.converters.pdf")
        mock_converters_pdf.PdfConverter = mock_pdf_converter_cls

        mock_models = types.ModuleType("marker.models")
        mock_models.create_model_dict = mock_create_model_dict

        with patch.dict(
            sys.modules,
            {
                "marker": types.ModuleType("marker"),
                "marker.converters": types.ModuleType("marker.converters"),
                "marker.converters.pdf": mock_converters_pdf,
                "marker.models": mock_models,
            },
        ):
            result = convert_high("/tmp/complex.pdf")

        assert result == "# High-quality output"
        mock_pdf_converter_cls.assert_called_once()
        mock_converter_instance.assert_called_once_with("/tmp/complex.pdf")

    def test_raises_import_error_when_not_installed(self) -> None:
        """If marker-pdf is not installed, ImportError is raised."""
        # Ensure marker modules are NOT available
        mods_to_remove = [k for k in sys.modules if k.startswith("marker")]
        saved = {}
        for k in mods_to_remove:
            saved[k] = sys.modules.pop(k)
        try:
            with pytest.raises(ImportError, match="marker-pdf is required"):
                convert_high("/tmp/test.pdf")
        finally:
            sys.modules.update(saved)


# ---------------------------------------------------------------------------
# convert — dispatcher
# ---------------------------------------------------------------------------


class TestConvertDispatcher:
    """REQ-008/009: convert() dispatches to the correct engine."""

    def test_dispatches_to_fast(self) -> None:
        with patch("pdf2md.core.converter.convert_fast", return_value="fast") as mock:
            result = convert("/tmp/test.pdf", quality="fast")
        mock.assert_called_once_with("/tmp/test.pdf", None)
        assert result == "fast"

    def test_dispatches_to_high(self) -> None:
        with patch("pdf2md.core.converter.convert_high", return_value="high") as mock:
            result = convert("/tmp/test.pdf", quality="high")
        mock.assert_called_once_with("/tmp/test.pdf", None)
        assert result == "high"

    def test_passes_pages_to_engine(self) -> None:
        with patch("pdf2md.core.converter.convert_fast", return_value="ok") as mock:
            convert("/tmp/test.pdf", quality="fast", pages=[1, 2])
        mock.assert_called_once_with("/tmp/test.pdf", [1, 2])

    def test_invalid_quality_raises(self) -> None:
        with pytest.raises(ValueError, match="Unknown quality mode"):
            convert("/tmp/test.pdf", quality="ultra")


class TestMarkerNotImportedInFastMode:
    """Scenario 012: Default mode does NOT invoke Marker."""

    def test_marker_not_imported_in_fast_mode(self) -> None:
        """When quality='fast', marker modules must not be imported."""
        # Remove any pre-existing marker from sys.modules
        marker_keys = [k for k in sys.modules if k.startswith("marker")]
        saved = {k: sys.modules.pop(k) for k in marker_keys}

        mock_pymupdf = MagicMock()
        mock_pymupdf.to_markdown.return_value = "output"

        try:
            with patch.dict(sys.modules, {"pymupdf4llm": mock_pymupdf}):
                convert("/tmp/test.pdf", quality="fast")
            # After fast-mode conversion, marker should not be in sys.modules
            assert not any(
                k.startswith("marker") for k in sys.modules
            ), "marker was imported during fast-mode conversion"
        finally:
            sys.modules.update(saved)
