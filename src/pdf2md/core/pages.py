"""Page range parsing and normalization for pdf2md."""

import re


def parse_pages(range_str: str) -> list[int]:
    """Parse a comma-separated page range string into a sorted, deduplicated list.

    Supported formats: "1-10", "3", "2-5,8", "1-3,7,10-12"
    All page numbers are 1-based.

    Args:
        range_str: Comma-separated page range string.

    Returns:
        Sorted, deduplicated list of 1-based page numbers.

    Raises:
        ValueError: If the range string is malformed or contains invalid values.
    """
    if not range_str or not range_str.strip():
        raise ValueError("Page range string cannot be empty.")

    pages: set[int] = set()

    for part in range_str.split(","):
        part = part.strip()
        if not part:
            raise ValueError(f"Invalid page range: {range_str!r}")

        if "-" in part:
            match = re.fullmatch(r"(\d+)-(\d+)", part)
            if not match:
                raise ValueError(f"Invalid page range segment: {part!r}")
            start, end = int(match.group(1)), int(match.group(2))
            if start < 1:
                raise ValueError(f"Page numbers must be >= 1, got {start}")
            if end < start:
                raise ValueError(f"Invalid range: {start}-{end} (start > end)")
            pages.update(range(start, end + 1))
        else:
            if not re.fullmatch(r"\d+", part):
                raise ValueError(f"Invalid page number: {part!r}")
            page = int(part)
            if page < 1:
                raise ValueError(f"Page numbers must be >= 1, got {page}")
            pages.add(page)

    return sorted(pages)


def normalize_pages_key(pages: list[int]) -> str:
    """Encode a sorted page list into a deterministic string for cache keys.

    Consecutive pages are collapsed into ranges for compactness:
    [1,2,3,5,7,8,9] -> "1-3,5,7-9"

    Args:
        pages: Sorted list of 1-based page numbers.

    Returns:
        Normalized string representation.
    """
    if not pages:
        return ""

    parts: list[str] = []
    start = pages[0]
    prev = pages[0]

    for p in pages[1:]:
        if p == prev + 1:
            prev = p
        else:
            parts.append(f"{start}-{prev}" if start != prev else str(start))
            start = p
            prev = p

    parts.append(f"{start}-{prev}" if start != prev else str(start))
    return ",".join(parts)
