"""SHA256 content-addressed cache for pdf2md conversion results."""

import hashlib
import logging
import os
from pathlib import Path

from .pages import normalize_pages_key

logger = logging.getLogger(__name__)

_CACHE_DIR = Path.home() / ".cache" / "pdf2md"
_BUF_SIZE = 65536  # 64 KB read chunks for hashing


def compute_hash(pdf_path: str) -> str:
    """Compute SHA256 hex digest of the raw file bytes.

    The hash is content-addressed: file name, path, and access time
    do NOT affect the result. (REQ-014)

    Args:
        pdf_path: Path to the PDF file.

    Returns:
        Hex-encoded SHA256 digest string.
    """
    sha = hashlib.sha256()
    with open(pdf_path, "rb") as f:
        while True:
            data = f.read(_BUF_SIZE)
            if not data:
                break
            sha.update(data)
    return sha.hexdigest()


def build_cache_key(
    file_hash: str,
    pages: list[int] | None = None,
    quality: str = "fast",
) -> str:
    """Build a deterministic cache filename from hash, pages, and quality.

    Different page ranges and quality modes are cached independently.
    Format: <sha256>_pages=<range>_quality=<mode>.md

    Args:
        file_hash: SHA256 hex digest of the PDF.
        pages: Optional sorted list of 1-based page numbers.
        quality: Conversion quality mode ("fast" or "high").

    Returns:
        Cache filename string (not a full path).
    """
    parts = [file_hash]
    if pages:
        parts.append(f"pages={normalize_pages_key(pages)}")
    parts.append(f"quality={quality}")
    return "_".join(parts) + ".md"


def _get_cache_root() -> Path:
    """Return the resolved cache root path."""
    return _CACHE_DIR.resolve()


def ensure_cache_dir() -> Path:
    """Create the cache directory with secure permissions if it doesn't exist.

    VT-Spec SEC-001 / T-02/E-01: Cache dir mode 0700.

    Returns:
        Resolved path to the cache directory.
    """
    cache_root = _get_cache_root()
    # VT-Spec SEC-001 / T-02/E-01: Create with 0700 permissions
    os.makedirs(cache_root, mode=0o700, exist_ok=True)
    logger.debug("Cache directory ensured at %s", cache_root)
    return cache_root


def _validate_cache_path(cache_root: Path, cache_key: str) -> Path:
    """Resolve and validate that the cache file path is under the cache root.

    VT-Spec SEC-001 / T-02: Prevent path traversal and symlink attacks.

    Args:
        cache_root: Resolved cache root directory.
        cache_key: Cache filename to validate.

    Returns:
        Resolved path to the cache file.

    Raises:
        ValueError: If the resolved path escapes the cache root.
    """
    target = (cache_root / cache_key).resolve()
    if not str(target).startswith(str(cache_root) + os.sep) and target != cache_root:
        raise ValueError(
            f"Cache path escapes cache root: {target} is not under {cache_root}"
        )
    return target


def cache_read(cache_key: str) -> str | None:
    """Read cached markdown content if it exists.

    VT-Spec SEC-001 / T-02: Validates resolved path is a descendant of cache root.

    Args:
        cache_key: Cache filename to read.

    Returns:
        Cached markdown string, or None on cache miss.
    """
    cache_root = ensure_cache_dir()
    try:
        target = _validate_cache_path(cache_root, cache_key)
    except ValueError:
        logger.warning("Rejected cache read: path validation failed for %s", cache_key)
        return None

    if not target.exists():
        logger.info("Cache miss: %s", cache_key)
        return None

    # VT-Spec SEC-001: Reject symlinks
    if target.is_symlink():
        logger.warning("Rejected cache read: %s is a symlink", cache_key)
        return None

    logger.info("Cache hit: %s", cache_key)
    with open(target, "r", encoding="utf-8") as f:
        return f.read()


def cache_write(cache_key: str, content: str, force: bool = False) -> None:
    """Write markdown content to the cache with secure file permissions.

    VT-Spec SEC-001 / T-02/E-01: O_NOFOLLOW to reject symlinks.
    VT-Spec SEC-002 / I-01: Mode 0600 via os.open with explicit mode.
    On force=False: O_EXCL prevents overwriting existing files.
    On force=True: O_TRUNC allows overwriting.

    Args:
        cache_key: Cache filename to write.
        content: Markdown content to cache.
        force: If True, overwrite existing cache entries.

    Raises:
        ValueError: If the resolved path escapes the cache root.
        OSError: If the file is a symlink (O_NOFOLLOW) or already exists (O_EXCL).
    """
    cache_root = ensure_cache_dir()
    target = _validate_cache_path(cache_root, cache_key)

    # VT-Spec SEC-001 / T-02/E-01: O_NOFOLLOW rejects symlinks
    # VT-Spec SEC-002 / I-01: Mode 0600 — never rely on umask
    flags = os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW
    if force:
        flags |= os.O_TRUNC
    else:
        flags |= os.O_EXCL

    fd = os.open(str(target), flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
    except BaseException:
        # fd is consumed by fdopen even on error; don't double-close
        raise

    logger.info("Cache write: %s (force=%s)", cache_key, force)
