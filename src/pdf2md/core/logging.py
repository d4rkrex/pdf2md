"""Structured logging configuration for pdf2md.

VT-Spec SEC-006 / R-01: Structured logging to stderr.
Logs operational metadata (hash, engine, cache status) — never file content.
"""

import logging
import sys

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s — %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"


def configure_logging(verbose: bool = False) -> None:
    """Configure logging to stderr with appropriate verbosity.

    Args:
        verbose: If True, set level to DEBUG. Otherwise WARNING.
    """
    level = logging.DEBUG if verbose else logging.WARNING
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT))

    root = logging.getLogger("pdf2md")
    root.setLevel(level)
    # Avoid duplicate handlers on repeated calls
    root.handlers.clear()
    root.addHandler(handler)
