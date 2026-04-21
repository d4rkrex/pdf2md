"""Command-line interface for pdf2md."""

import argparse
import logging
import sys
from pathlib import Path

from . import __version__
from .core.cache import build_cache_key, cache_read, cache_write, compute_hash
from .core.converter import convert
from .core.logging import configure_logging
from .core.pages import parse_pages
from .core.validator import DEFAULT_MAX_SIZE, validate_input

logger = logging.getLogger(__name__)


def create_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser.

    Flags defined per REQ-002, REQ-003, REQ-006, REQ-007, REQ-009.
    SEC-007 / D-01: --max-size flag (default 500 MB).
    SEC-006 / R-01: --verbose flag for structured logging.
    """
    parser = argparse.ArgumentParser(
        prog="pdf2md",
        description="Convert PDF files to markdown optimized for LLM consumption.",
    )

    parser.add_argument(
        "input",
        help="Path to the input PDF file.",
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="Write markdown to this file instead of stdout.",
    )
    parser.add_argument(
        "--pages", "-p",
        type=str,
        default=None,
        help="Page range to extract (e.g. '1-10', '3', '2-5,8').",
    )
    parser.add_argument(
        "--quality", "-q",
        choices=["fast", "high"],
        default="fast",
        help="Conversion quality: 'fast' (pymupdf4llm) or 'high' (marker). Default: fast.",
    )
    parser.add_argument(
        "--force", "-f",
        action="store_true",
        default=False,
        help="Bypass cache and re-run conversion. Overwrites existing cache and output files.",
    )
    # VT-Spec SEC-007 / D-01: Configurable file size limit
    parser.add_argument(
        "--max-size",
        type=int,
        default=DEFAULT_MAX_SIZE,
        help=f"Maximum input file size in bytes (default: {DEFAULT_MAX_SIZE:,}).",
    )
    # VT-Spec SEC-006 / R-01: Structured logging flag
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        default=False,
        help="Enable verbose structured logging to stderr.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"pdf2md {__version__}",
    )

    return parser


def _validate_output_path(output: str, force: bool) -> Path:
    """Validate and resolve the --output path.

    VT-Spec SEC-005 / T-04: Refuse to overwrite existing files without --force.

    Args:
        output: User-supplied output path.
        force: Whether --force was provided.

    Returns:
        Resolved output Path.

    Raises:
        SystemExit: If the file exists and --force is not set.
    """
    resolved = Path(output).resolve()
    if resolved.exists() and not force:
        print(
            f"Error: Output file already exists: {resolved}\n"
            "Use --force to overwrite.",
            file=sys.stderr,
        )
        sys.exit(1)
    logger.info("Output path: %s", resolved)
    return resolved


def main(argv: list[str] | None = None) -> None:
    """Main CLI orchestration.

    Wires together: parse args → configure logging → validate input →
    compute hash → check cache → convert on miss → output result.
    """
    parser = create_parser()
    args = parser.parse_args(argv)

    # (2) Configure logging based on --verbose
    configure_logging(args.verbose)

    try:
        # (3–4) Validate input file (existence, extension, size, magic bytes)
        validate_input(args.input, max_size=args.max_size)
        logger.info("Input validated: %s", args.input)

        # Parse pages if provided
        pages: list[int] | None = None
        if args.pages:
            pages = parse_pages(args.pages)
            logger.info("Page range: %s", pages)

        # Validate output path if provided
        output_path: Path | None = None
        if args.output:
            output_path = _validate_output_path(args.output, args.force)

        # (5) Compute SHA256 hash
        file_hash = compute_hash(args.input)
        logger.info("SHA256: %s", file_hash)

        # (6) Build cache key
        cache_key = build_cache_key(file_hash, pages=pages, quality=args.quality)
        logger.info("Cache key: %s", cache_key)

        # (7) Check cache (unless --force)
        markdown: str | None = None
        if not args.force:
            markdown = cache_read(cache_key)

        # (8) On miss: run converter and write cache
        if markdown is None:
            logger.info("Engine: %s", args.quality)
            markdown = convert(args.input, quality=args.quality, pages=pages)
            try:
                cache_write(cache_key, markdown, force=args.force)
            except OSError as e:
                # Cache write failure is non-fatal — log and continue
                logger.warning("Cache write failed: %s", e)

        # (9) Output to file or stdout
        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(markdown)
            logger.info("Written to %s", output_path)
        else:
            sys.stdout.write(markdown)

    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(2)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except ImportError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        logger.error("Unexpected error: %s", e)
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
