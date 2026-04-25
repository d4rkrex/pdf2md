"""PDF to markdown conversion engines."""

import logging

logger = logging.getLogger(__name__)


def convert_fast(pdf_path: str, pages: list[int] | None = None) -> str:
    """Convert PDF to markdown using pymupdf4llm (fast mode, no ML models).

    Args:
        pdf_path: Path to the PDF file.
        pages: Optional 1-based page numbers to extract.

    Returns:
        Markdown string of the converted PDF content.
    """
    import pymupdf4llm

    # pymupdf4llm.to_markdown accepts 0-based page_numbers
    page_numbers = [p - 1 for p in pages] if pages else None
    logger.info("Converting with fast engine (pymupdf4llm)")
    return pymupdf4llm.to_markdown(pdf_path, pages=page_numbers)


def convert_high(pdf_path: str, pages: list[int] | None = None) -> str:
    """Convert PDF to markdown using the marker library (high-quality mode).

    Marker is lazy-imported only when this function is called.

    Args:
        pdf_path: Path to the PDF file.
        pages: Optional 1-based page numbers to extract.

    Returns:
        Markdown string of the converted PDF content.

    Raises:
        ImportError: If marker-pdf is not installed.
    """
    # VT-Spec SEC-004 / T-03/E-02: Import marker as Python library only — never shell=True
    try:
        from marker.converters.pdf import PdfConverter
        from marker.models import create_model_dict
    except ImportError as err:
        raise ImportError(
            "marker-pdf is required for high-quality mode. "
            "Install it with: pip install 'pdf2md[high]'"
        ) from err

    logger.info("Converting with high-quality engine (marker)")
    converter = PdfConverter(artifact_dict=create_model_dict())
    rendered = converter(pdf_path)
    markdown = rendered.markdown

    # Filter pages if requested (marker converts all pages, so we slice after)
    if pages and hasattr(rendered, "children") and rendered.children:
        selected = []
        for child in rendered.children:
            if hasattr(child, "page_id") and (child.page_id + 1) in pages:
                if hasattr(child, "markdown"):
                    selected.append(child.markdown)
        if selected:
            markdown = "\n\n".join(selected)

    return markdown


def convert(
    pdf_path: str, quality: str = "fast", pages: list[int] | None = None
) -> str:
    """Dispatch PDF conversion to the appropriate engine.

    Args:
        pdf_path: Path to the PDF file.
        quality: Conversion quality — "fast" (default) or "high".
        pages: Optional 1-based page numbers to extract.

    Returns:
        Markdown string of the converted PDF content.

    Raises:
        ValueError: If quality is not "fast" or "high".
    """
    if quality == "fast":
        return convert_fast(pdf_path, pages)
    elif quality == "high":
        return convert_high(pdf_path, pages)
    else:
        raise ValueError(f"Unknown quality mode: {quality!r}. Use 'fast' or 'high'.")
