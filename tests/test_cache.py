"""Unit tests for pdf2md.core.cache — TASK-022.

Covers: REQ-004/005/006/013/014, Scenarios 001/003/004/005/009/011/016/017,
        SEC-001 (symlink hardening), SEC-002 (file permissions).
"""

import hashlib
import os
import stat
from pathlib import Path

import pytest

from pdf2md.core.cache import (
    build_cache_key,
    cache_read,
    cache_write,
    compute_hash,
    ensure_cache_dir,
)


# ---------------------------------------------------------------------------
# compute_hash
# ---------------------------------------------------------------------------


class TestComputeHash:
    """REQ-014 / Scenario 017: Content-addressed hashing."""

    def test_returns_sha256_hex(self, valid_pdf_in_tmp: Path) -> None:
        h = compute_hash(str(valid_pdf_in_tmp))
        assert len(h) == 64  # hex-encoded SHA256
        assert all(c in "0123456789abcdef" for c in h)

    def test_same_content_same_hash(self, tmp_path: Path) -> None:
        """Scenario 017: same bytes → same hash regardless of path."""
        content = b"identical content"
        a = tmp_path / "a.pdf"
        b = tmp_path / "subdir" / "b.pdf"
        b.parent.mkdir()
        a.write_bytes(content)
        b.write_bytes(content)
        assert compute_hash(str(a)) == compute_hash(str(b))

    def test_different_content_different_hash(self, tmp_path: Path) -> None:
        a = tmp_path / "a.pdf"
        b = tmp_path / "b.pdf"
        a.write_bytes(b"content-a")
        b.write_bytes(b"content-b")
        assert compute_hash(str(a)) != compute_hash(str(b))

    def test_matches_stdlib_hashlib(self, valid_pdf_in_tmp: Path) -> None:
        expected = hashlib.sha256(valid_pdf_in_tmp.read_bytes()).hexdigest()
        assert compute_hash(str(valid_pdf_in_tmp)) == expected


# ---------------------------------------------------------------------------
# build_cache_key
# ---------------------------------------------------------------------------


class TestBuildCacheKey:
    """REQ-007/014, Scenario 009/011: deterministic cache keys."""

    _HASH = "a" * 64

    def test_basic_key(self) -> None:
        key = build_cache_key(self._HASH)
        assert key == f"{self._HASH}_quality=fast.md"

    def test_with_pages_differs(self) -> None:
        """Scenario 009: page-range cached independently."""
        k1 = build_cache_key(self._HASH)
        k2 = build_cache_key(self._HASH, pages=[1, 2, 3])
        assert k1 != k2
        assert "pages=" in k2

    def test_quality_high_differs(self) -> None:
        """Scenario 011: quality mode in cache key."""
        k_fast = build_cache_key(self._HASH, quality="fast")
        k_high = build_cache_key(self._HASH, quality="high")
        assert k_fast != k_high
        assert "quality=fast" in k_fast
        assert "quality=high" in k_high

    def test_deterministic(self) -> None:
        k1 = build_cache_key(self._HASH, pages=[1, 2, 3], quality="high")
        k2 = build_cache_key(self._HASH, pages=[1, 2, 3], quality="high")
        assert k1 == k2


# ---------------------------------------------------------------------------
# ensure_cache_dir
# ---------------------------------------------------------------------------


class TestEnsureCacheDir:
    """Scenario 016 + SEC-001: Cache directory auto-created with mode 0700."""

    def test_creates_directory(self, cache_dir: Path) -> None:
        result = ensure_cache_dir()
        assert result.is_dir()

    def test_directory_mode_0700(self, cache_dir: Path) -> None:
        """VT-Spec SEC-001 / T-02/E-01: mode 0700 on cache dir."""
        ensure_cache_dir()
        mode = stat.S_IMODE(cache_dir.stat().st_mode)
        assert mode == 0o700, f"Expected 0700, got {oct(mode)}"

    def test_idempotent(self, cache_dir: Path) -> None:
        ensure_cache_dir()
        ensure_cache_dir()
        assert cache_dir.is_dir()


# ---------------------------------------------------------------------------
# cache_read / cache_write (miss, hit, force)
# ---------------------------------------------------------------------------


class TestCacheMissAndHit:
    """Scenarios 001/003: cache miss then hit."""

    def test_cache_miss_returns_none(self, cache_dir: Path) -> None:
        assert cache_read("nonexistent_key.md") is None

    def test_write_then_read(self, cache_dir: Path) -> None:
        """Scenario 003: second run returns cached content."""
        key = "abc123_quality=fast.md"
        content = "# Converted markdown"
        cache_write(key, content)
        assert cache_read(key) == content

    def test_cache_miss_after_content_change(self, cache_dir: Path) -> None:
        """Scenario 004: different hash → different key → miss."""
        key1 = build_cache_key("a" * 64)
        key2 = build_cache_key("b" * 64)
        cache_write(key1, "first")
        assert cache_read(key2) is None

    def test_force_overwrites_existing(self, cache_dir: Path) -> None:
        """Scenario 005: --force overwrites cache entry."""
        key = "force_test_quality=fast.md"
        cache_write(key, "original")
        cache_write(key, "updated", force=True)
        assert cache_read(key) == "updated"

    def test_write_without_force_fails_on_existing(self, cache_dir: Path) -> None:
        """O_EXCL prevents accidental overwrite without --force."""
        key = "excl_test_quality=fast.md"
        cache_write(key, "first")
        with pytest.raises(OSError):
            cache_write(key, "second", force=False)


# ---------------------------------------------------------------------------
# SEC-002 / I-01: File permissions
# ---------------------------------------------------------------------------


class TestCacheFilePermissions:
    """VT-Spec SEC-002 / I-01: Cache files must have mode 0600."""

    def test_written_file_mode_0600(self, cache_dir: Path) -> None:
        key = "perms_test_quality=fast.md"
        cache_write(key, "content")
        target = cache_dir / key
        mode = stat.S_IMODE(target.stat().st_mode)
        assert mode == 0o600, f"Expected 0600, got {oct(mode)}"


# ---------------------------------------------------------------------------
# SEC-001 / T-02: Symlink rejection + path traversal
# ---------------------------------------------------------------------------


class TestSymlinkRejection:
    """VT-Spec SEC-001 / T-02/E-01: Symlink in cache dir is rejected."""

    def test_cache_write_rejects_symlink(self, cache_dir: Path) -> None:
        """AC-001: symlink cache poisoning — cache_write must refuse symlinks.

        _validate_cache_path resolves symlinks. If the resolved target escapes
        the cache root, ValueError is raised. O_NOFOLLOW provides defense-in-depth
        against TOCTOU races.
        """
        ensure_cache_dir()

        # Symlink pointing outside cache root → ValueError from path validation
        key_external = "symlink_ext_quality=fast.md"
        evil_target = cache_dir.parent / "evil_file"
        evil_target.write_text("should not be overwritten")
        (cache_dir / key_external).symlink_to(evil_target)
        with pytest.raises((ValueError, OSError)):
            cache_write(key_external, "malicious content", force=True)
        assert evil_target.read_text() == "should not be overwritten"

    def test_o_nofollow_rejects_raw_symlink(self, cache_dir: Path) -> None:
        """Defense-in-depth: O_NOFOLLOW flag rejects symlinks at the OS level.

        Bypass _validate_cache_path to test the os.open O_NOFOLLOW directly.
        """
        ensure_cache_dir()
        target_file = cache_dir / "legit.md"
        target_file.write_text("real content")
        symlink_file = cache_dir / "link.md"
        symlink_file.symlink_to(target_file)

        # Direct os.open with O_NOFOLLOW on a symlink path must raise
        flags = os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW | os.O_TRUNC
        with pytest.raises(OSError):
            os.open(str(symlink_file), flags, 0o600)

    def test_cache_read_rejects_symlink(self, cache_dir: Path) -> None:
        """AC-001: symlink in cache dir — cache_read returns None."""
        ensure_cache_dir()
        key = "symlink_read_quality=fast.md"
        real_file = cache_dir.parent / "real_content"
        real_file.write_text("secret data")
        symlink_path = cache_dir / key
        symlink_path.symlink_to(real_file)
        # cache_read should reject the symlink and return None
        assert cache_read(key) is None


class TestPathTraversal:
    """VT-Spec SEC-001 / T-02: Path traversal in cache key is rejected."""

    def test_dotdot_in_key_rejected_on_write(self, cache_dir: Path) -> None:
        with pytest.raises(ValueError, match="escapes cache root"):
            cache_write("../../etc/passwd", "malicious")

    def test_dotdot_in_key_rejected_on_read(self, cache_dir: Path) -> None:
        # Should return None (path validation fails, logged as warning)
        assert cache_read("../../etc/shadow") is None
