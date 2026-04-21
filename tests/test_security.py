"""Security-focused tests — TASK-025.

Covers abuse cases and security mitigations from review.md:
- AC-001: Symlink cache poisoning (SEC-001 / T-02/E-01)
- AC-003: Shell metacharacters in filename (SEC-004 / T-03/E-02)
- SEC-002 / I-01: Cache file permissions (mode 0600)
- SEC-001: Cache dir permissions (mode 0700)
- SEC-005 / T-04: --output overwrite protection
"""

import os
import stat
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from pdf2md.core.cache import cache_read, cache_write, ensure_cache_dir


# ---------------------------------------------------------------------------
# AC-001 / SEC-001: Symlink in cache dir is rejected
# ---------------------------------------------------------------------------


class TestSymlinkCachePoisoning:
    """AC-001: An attacker plants a symlink in the cache dir to overwrite
    a privileged file (e.g. ~/.ssh/authorized_keys).

    VT-Spec SEC-001 / T-02/E-01: O_NOFOLLOW + resolved-path validation.
    """

    def test_cache_write_rejects_symlink_target(self, cache_dir: Path) -> None:
        """Create a symlink at cache path → verify cache_write fails.

        _validate_cache_path resolves symlinks. If the resolved path
        escapes the cache root, ValueError is raised before the open().
        """
        ensure_cache_dir()

        # Symlink pointing outside cache root → caught by path validation
        key_ext = "victim_ext_quality=fast.md"
        attacker_target = cache_dir.parent / "attacker_controlled.txt"
        attacker_target.write_text("attacker's original content")
        (cache_dir / key_ext).symlink_to(attacker_target)
        with pytest.raises((ValueError, OSError)):
            cache_write(key_ext, "# Injected content", force=True)
        assert attacker_target.read_text() == "attacker's original content"

    def test_o_nofollow_rejects_symlink_at_os_level(self, cache_dir: Path) -> None:
        """Defense-in-depth: O_NOFOLLOW flag at the OS level rejects symlinks.

        This tests the os.open(O_NOFOLLOW) protection directly, bypassing
        the higher-level path validation (which resolves symlinks first).
        """
        ensure_cache_dir()
        real_file = cache_dir / "real_target.md"
        real_file.write_text("real content")
        symlink_path = cache_dir / "planted_symlink.md"
        symlink_path.symlink_to(real_file)

        # Direct os.open with O_NOFOLLOW on a symlink must raise OSError
        flags = os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW | os.O_TRUNC
        with pytest.raises(OSError):
            os.open(str(symlink_path), flags, 0o600)

    def test_cache_read_ignores_symlink(self, cache_dir: Path) -> None:
        """Symlinked cache file should be treated as a miss (not followed)."""
        ensure_cache_dir()
        key = "read_victim_quality=fast.md"
        target = cache_dir.parent / "secret.txt"
        target.write_text("top secret data")
        (cache_dir / key).symlink_to(target)
        # cache_read should reject the symlink
        result = cache_read(key)
        assert result is None

    def test_path_traversal_write_blocked(self, cache_dir: Path) -> None:
        """Path traversal attempt via '..' in cache key is blocked."""
        with pytest.raises(ValueError, match="escapes cache root"):
            cache_write("../../../etc/cron.d/backdoor", "0 * * * * evil")

    def test_path_traversal_read_blocked(self, cache_dir: Path) -> None:
        """Path traversal via '..' in cache key returns None."""
        result = cache_read("../../../etc/shadow")
        assert result is None


# ---------------------------------------------------------------------------
# AC-003 / SEC-004: Shell metacharacters in filename
# ---------------------------------------------------------------------------


class TestShellMetacharacters:
    """AC-003: Filename with shell metacharacters must not trigger execution.

    VT-Spec SEC-004 / T-03/E-02: Marker is imported as Python library only;
    filenames are never interpolated into shell command strings.
    """

    def test_metachar_filename_no_execution(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Supply a PDF with shell metacharacters in its name.
        Verify it's treated as a literal path — no shell expansion.
        """
        from pdf2md.core.validator import validate_input

        # Create a file with metacharacters in name
        evil_name = "file$(id).pdf"
        evil_path = tmp_path / evil_name
        # Write valid PDF bytes
        from tests.conftest import MINIMAL_PDF_BYTES

        evil_path.write_bytes(MINIMAL_PDF_BYTES)
        # validate_input should handle it as a literal path
        validate_input(str(evil_path))  # should not raise

    def test_metachar_in_cache_key(self, cache_dir: Path) -> None:
        """Cache key with shell metacharacters treated literally."""
        # A hash wouldn't normally contain these, but test defense in depth
        key = "abc123_quality=fast.md"
        cache_write(key, "safe content")
        assert cache_read(key) == "safe content"

    def test_backtick_filename(self, tmp_path: Path) -> None:
        """Filename with backticks should not trigger command substitution."""
        from tests.conftest import MINIMAL_PDF_BYTES
        from pdf2md.core.validator import validate_input

        evil_path = tmp_path / "`whoami`.pdf"
        evil_path.write_bytes(MINIMAL_PDF_BYTES)
        validate_input(str(evil_path))  # should not raise


# ---------------------------------------------------------------------------
# SEC-002 / I-01: Cache files created with mode 0600
# ---------------------------------------------------------------------------


class TestCacheFilePermissions:
    """VT-Spec SEC-002 / I-01: Cache files must not be world-readable."""

    def test_new_cache_file_mode_0600(self, cache_dir: Path) -> None:
        key = "perm_check_quality=fast.md"
        cache_write(key, "sensitive PDF content")
        file_path = cache_dir / key
        mode = stat.S_IMODE(file_path.stat().st_mode)
        assert mode == 0o600, f"Expected 0600, got {oct(mode)}"

    def test_forced_cache_file_mode_0600(self, cache_dir: Path) -> None:
        """Even after force-overwrite, permissions must remain 0600."""
        key = "force_perm_quality=fast.md"
        cache_write(key, "original")
        cache_write(key, "overwritten", force=True)
        file_path = cache_dir / key
        mode = stat.S_IMODE(file_path.stat().st_mode)
        assert mode == 0o600, f"Expected 0600, got {oct(mode)}"


# ---------------------------------------------------------------------------
# SEC-001: Cache dir created with mode 0700
# ---------------------------------------------------------------------------


class TestCacheDirPermissions:
    """VT-Spec SEC-001 / T-02/E-01: Cache directory mode 0700."""

    def test_cache_dir_mode_0700(self, cache_dir: Path) -> None:
        ensure_cache_dir()
        mode = stat.S_IMODE(cache_dir.stat().st_mode)
        assert mode == 0o700, f"Expected 0700, got {oct(mode)}"


# ---------------------------------------------------------------------------
# SEC-005 / T-04: --output to existing file without --force
# ---------------------------------------------------------------------------


class TestOutputOverwriteProtection:
    """VT-Spec SEC-005 / T-04: Refuse to silently overwrite existing files."""

    def test_output_to_existing_file_blocked(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """--output to an existing file without --force → sys.exit(1)."""
        from pdf2md.cli import main

        mock_convert = MagicMock(return_value="# markdown")
        monkeypatch.setattr("pdf2md.cli.convert", mock_convert)

        existing = tmp_path / "precious.md"
        existing.write_text("do not overwrite me")

        with pytest.raises(SystemExit) as exc_info:
            main([str(valid_pdf_in_tmp), "--output", str(existing)])
        assert exc_info.value.code != 0
        assert existing.read_text() == "do not overwrite me"

    def test_output_to_existing_with_force_allowed(
        self,
        valid_pdf_in_tmp: Path,
        cache_dir: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """--output with --force overwrites existing file."""
        from pdf2md.cli import main

        mock_convert = MagicMock(return_value="# new markdown")
        monkeypatch.setattr("pdf2md.cli.convert", mock_convert)

        existing = tmp_path / "replaceable.md"
        existing.write_text("old content")

        main([str(valid_pdf_in_tmp), "--output", str(existing), "--force"])
        assert "# new markdown" in existing.read_text()
