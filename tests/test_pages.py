"""Unit tests for pdf2md.core.pages — TASK-021.

Covers: REQ-007 (page range filtering), Scenarios 006–008.
"""

import pytest

from pdf2md.core.pages import normalize_pages_key, parse_pages


class TestParsePages:
    """parse_pages() converts range strings to sorted, deduplicated int lists."""

    # --- Scenario 006: single range ---
    def test_single_range_1_10(self) -> None:
        assert parse_pages("1-10") == list(range(1, 11))

    def test_single_range_5_8(self) -> None:
        assert parse_pages("5-8") == [5, 6, 7, 8]

    # --- Scenario 007: single page ---
    def test_single_page(self) -> None:
        assert parse_pages("5") == [5]

    def test_single_page_1(self) -> None:
        assert parse_pages("1") == [1]

    # --- Scenario 008: discontiguous pages ---
    def test_discontiguous(self) -> None:
        assert parse_pages("2-4,8,15-17") == [2, 3, 4, 8, 15, 16, 17]

    def test_discontiguous_complex(self) -> None:
        assert parse_pages("1-3,7,10-12") == [1, 2, 3, 7, 10, 11, 12]

    # --- Deduplication ---
    def test_duplicate_pages_are_removed(self) -> None:
        # "1-5,3-7" has overlap at 3,4,5
        result = parse_pages("1-5,3-7")
        assert result == [1, 2, 3, 4, 5, 6, 7]

    # --- Whitespace tolerance (around commas only) ---
    def test_whitespace_around_commas(self) -> None:
        """Whitespace around comma-separated parts is trimmed."""
        assert parse_pages(" 2-4 , 8 ") == [2, 3, 4, 8]

    # --- Invalid input ---
    def test_empty_string_raises(self) -> None:
        with pytest.raises(ValueError, match="empty"):
            parse_pages("")

    def test_whitespace_only_raises(self) -> None:
        with pytest.raises(ValueError, match="empty"):
            parse_pages("   ")

    def test_non_numeric_raises(self) -> None:
        with pytest.raises(ValueError):
            parse_pages("abc")

    def test_negative_page_raises(self) -> None:
        with pytest.raises(ValueError):
            parse_pages("-1")

    def test_reversed_range_raises(self) -> None:
        with pytest.raises(ValueError, match="start > end"):
            parse_pages("10-5")

    def test_trailing_comma_raises(self) -> None:
        with pytest.raises(ValueError):
            parse_pages("1,2,")

    def test_zero_page_raises(self) -> None:
        with pytest.raises(ValueError):
            parse_pages("0")


class TestNormalizePagesKey:
    """normalize_pages_key() collapses consecutive pages into ranges."""

    def test_consecutive_range(self) -> None:
        assert normalize_pages_key([1, 2, 3, 4, 5]) == "1-5"

    def test_single_page(self) -> None:
        assert normalize_pages_key([5]) == "5"

    def test_mixed(self) -> None:
        assert normalize_pages_key([1, 2, 3, 5, 7, 8, 9]) == "1-3,5,7-9"

    def test_empty_list(self) -> None:
        assert normalize_pages_key([]) == ""

    def test_non_consecutive_singles(self) -> None:
        assert normalize_pages_key([1, 3, 5]) == "1,3,5"

    def test_consistency_with_parse_pages(self) -> None:
        """normalize_pages_key(parse_pages(s)) produces stable keys."""
        pages = parse_pages("2-4,8,15-17")
        key = normalize_pages_key(pages)
        # Re-parse the key and normalize again — must be identical
        pages2 = parse_pages(key)
        assert normalize_pages_key(pages2) == key
