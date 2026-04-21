"""Input file validation for pdf2md."""

import os
from pathlib import Path

# VT-Spec SEC-007 / D-01: Default max file size (500 MB)
DEFAULT_MAX_SIZE = 500 * 1024 * 1024

# PDF magic bytes
_PDF_MAGIC = b"%PDF"


def validate_input(path: str, max_size: int = DEFAULT_MAX_SIZE) -> None:
    """Validate that the input file is a readable, correctly-sized PDF.

    Checks are performed in order:
    1. File exists
    2. Extension is .pdf
    3. File size is within limit (SEC-007 / D-01: reject before parsing)
    4. PDF magic bytes present

    Args:
        path: Path to the input file.
        max_size: Maximum allowed file size in bytes.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If extension is wrong, size exceeds limit, or magic bytes missing.
    """
    p = Path(path)

    # (a) File exists
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    # (b) Extension check
    if p.suffix.lower() != ".pdf":
        raise ValueError(f"Unsupported file format: {p.suffix!r}. Only .pdf files are accepted.")

    # (c) VT-Spec SEC-003 / T-01 + SEC-007 / D-01: Reject oversized files before parsing
    file_size = os.path.getsize(path)
    if file_size > max_size:
        raise ValueError(
            f"File size ({file_size:,} bytes) exceeds maximum allowed size "
            f"({max_size:,} bytes). Use --max-size to increase the limit."
        )

    # (d) PDF magic bytes
    with open(path, "rb") as f:
        header = f.read(4)
    if header != _PDF_MAGIC:
        raise ValueError(f"File does not appear to be a valid PDF (missing %PDF header): {path}")
