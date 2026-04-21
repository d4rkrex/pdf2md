# pdf2md

**PDF → Markdown, optimized for AI agents.**

Convert PDF files into clean markdown that LLMs and coding agents can actually consume.
Fast mode for quick jobs, high-quality mode for complex layouts — with a content-addressed
cache so you never convert the same file twice.

---

## Table of Contents

- [What It Does](#what-it-does)
- [Key Features](#key-features)
- [How It Works](#how-it-works)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [CLI Reference](#cli-reference)
- [Cache System](#cache-system)
- [Security](#security)
- [Development](#development)
- [What It's Good For](#what-its-good-for)
- [What It's NOT For](#what-its-not-for)
- [Tech Stack](#tech-stack)
- [License](#license)

---

## What It Does

`pdf2md` is a command-line tool that converts PDF files to markdown text optimized for
consumption by LLMs and AI coding agents. It uses `pymupdf4llm` for fast, no-frills
conversion by default, or the `marker` library when you need higher fidelity on complex
tables and math. Every conversion result is cached by content hash — so the second time you
convert the same PDF, it's instant.

## Key Features

- **Two conversion engines** — `pymupdf4llm` (fast, no ML) and `marker` (high-quality, ML-powered)
- **SHA256 content-addressed cache** — same bytes = same cache hit, regardless of filename or path
- **Page range filtering** — extract only the pages you need (`--pages 1-10,15,20-25`)
- **Security-hardened cache** — symlink protection (`O_NOFOLLOW`), strict permissions (`0700`/`0600`), path traversal prevention
- **Output overwrite protection** — won't clobber existing files unless you pass `--force`
- **Structured logging** — `--verbose` logs hash, engine, cache status to stderr (never file content)
- **Configurable file size limit** — rejects oversized PDFs before parsing (default: 500 MB)
- **Zero config** — works out of the box with sensible defaults

## How It Works

### Pipeline

```mermaid
flowchart LR
    A["PDF File"] --> B["Validate Input"]
    B --> C["SHA256 Hash"]
    C --> D{"Cache\nHit?"}
    D -- Yes --> G["Output\nMarkdown"]
    D -- No --> E["Convert\n(fast / high)"]
    E --> F["Write Cache"]
    F --> G
    G --> H["stdout or\n--output file"]

    style A fill:#f9f,stroke:#333
    style D fill:#ff9,stroke:#333
    style G fill:#9f9,stroke:#333
```

### ASCII Version (for terminals)

```
┌──────────┐    ┌──────────┐    ┌─────────┐    ┌───────────┐
│ PDF File │───▶│ Validate │───▶│ SHA256  │───▶│ Cache Hit?│
└──────────┘    │ • exists │    │  Hash   │    └─────┬─────┘
                │ • .pdf   │    └─────────┘        │     │
                │ • size   │                      Yes    No
                │ • magic  │                       │     │
                └──────────┘                       │     ▼
                                                   │  ┌──────────┐
                                                   │  │ Convert  │
                                                   │  │fast/high │
                                                   │  └────┬─────┘
                                                   │       │
                                                   │       ▼
                                                   │  ┌──────────┐
                                                   │  │  Cache    │
                                                   │  │  Write    │
                                                   │  └────┬─────┘
                                                   │       │
                                                   ▼       ▼
                                               ┌──────────────┐
                                               │   Output     │
                                               │ stdout / file│
                                               └──────────────┘
```

### Step by Step

1. **Validate** — Checks the file exists, has a `.pdf` extension, is under the size limit, and starts with `%PDF` magic bytes.
2. **Hash** — Computes a SHA256 digest of the raw file bytes (content-addressed, so path/name don't matter).
3. **Cache lookup** — Builds a cache key from the hash + page range + quality mode. If a cached `.md` exists, returns it immediately.
4. **Convert** — On cache miss, dispatches to the selected engine (`pymupdf4llm` or `marker`).
5. **Cache write** — Stores the result in `~/.cache/pdf2md/` with hardened file permissions.
6. **Output** — Writes markdown to stdout (default) or to a file (`--output`).

## Architecture

### Module Structure

```mermaid
graph TD
    CLI["cli.py<br/>Argument parsing &amp; orchestration"] --> VAL["validator.py<br/>Input validation"]
    CLI --> CACHE["cache.py<br/>SHA256 cache read/write"]
    CLI --> CONV["converter.py<br/>Engine dispatch"]
    CLI --> LOG["logging.py<br/>Structured logging"]
    CLI --> PAGES["pages.py<br/>Page range parsing"]
    CACHE --> PAGES
    CONV --> PYMUPDF["pymupdf4llm<br/>(fast engine)"]
    CONV --> MARKER["marker-pdf<br/>(high-quality engine)"]

    style CLI fill:#e1f5fe,stroke:#0288d1
    style CACHE fill:#fff3e0,stroke:#ef6c00
    style CONV fill:#e8f5e9,stroke:#388e3c
```

### Directory Tree

```
src/pdf2md/
├── __init__.py          # Package version (__version__ = "0.1.0")
├── __main__.py          # Entry point for `python -m pdf2md`
├── cli.py               # CLI argument parsing and main orchestration
└── core/
    ├── cache.py          # SHA256 content-addressed cache with security hardening
    ├── converter.py      # Conversion engine dispatch (fast / high)
    ├── logging.py        # Structured logging to stderr
    ├── pages.py          # Page range parsing and normalization
    └── validator.py      # Input file validation (exists, extension, size, magic bytes)
```

## Quick Start

### Prerequisites

- **Python 3.10+**
- **[uv](https://docs.astral.sh/uv/)** (recommended) — or pip

### Installation

```bash
# Clone the repository
git clone https://github.com/pdf2md/pdf2md.git
cd pdf2md

# Install with uv (recommended)
uv sync

# Or install with pip
pip install .
```

To enable **high-quality mode** (uses the `marker` ML library):

```bash
# With uv
uv sync --all-extras

# Or with pip
pip install '.[high]'
```

### Basic Usage

```bash
# Convert a PDF and print markdown to stdout
pdf2md report.pdf

# Save to a file
pdf2md report.pdf --output report.md

# Extract only pages 1-10
pdf2md report.pdf --pages 1-10 --output summary.md

# High-quality mode (better tables and math, requires marker)
pdf2md report.pdf --quality high --output report.md

# Force re-conversion (bypass cache)
pdf2md report.pdf --force --output report.md

# Verbose logging (see hash, engine, cache status on stderr)
pdf2md report.pdf --verbose --output report.md

# Combine flags
pdf2md report.pdf -q high -p 1-5,10-15 -o extract.md -v

# Use with python -m
python -m pdf2md report.pdf
```

### Pipe to Another Tool

```bash
# Feed markdown directly to an LLM CLI
pdf2md report.pdf | llm "Summarize this document"

# Pipe to clipboard (macOS)
pdf2md report.pdf | pbcopy

# Pipe to clipboard (Linux/Wayland)
pdf2md report.pdf | wl-copy
```

## CLI Reference

| Flag | Short | Type | Default | Description |
|------|-------|------|---------|-------------|
| `input` | — | positional | *(required)* | Path to the input PDF file |
| `--output` | `-o` | string | `None` (stdout) | Write markdown to this file instead of stdout |
| `--pages` | `-p` | string | `None` (all pages) | Page range to extract (e.g. `1-10`, `3`, `2-5,8`) |
| `--quality` | `-q` | choice | `fast` | Conversion quality: `fast` (pymupdf4llm) or `high` (marker) |
| `--force` | `-f` | flag | `False` | Bypass cache, re-run conversion, overwrite existing cache/output files |
| `--max-size` | — | int | `524288000` (500 MB) | Maximum input file size in bytes; rejects before parsing |
| `--verbose` | `-v` | flag | `False` | Enable verbose structured logging to stderr |
| `--version` | — | flag | — | Print version and exit |

### Page Range Syntax

| Format | Meaning | Example |
|--------|---------|---------|
| `N` | Single page | `--pages 5` → page 5 only |
| `N-M` | Inclusive range | `--pages 1-10` → pages 1 through 10 |
| `N-M,X` | Range + individual | `--pages 1-5,8` → pages 1–5 and 8 |
| `N-M,X-Y` | Multiple ranges | `--pages 1-3,7,10-12` → pages 1, 2, 3, 7, 10, 11, 12 |

All page numbers are **1-based**. Duplicates are deduplicated and the result is sorted.

### Exit Codes

| Code | Meaning |
|------|---------|
| `0` | Success |
| `1` | Validation error (bad extension, oversized file, missing magic bytes, output exists) |
| `2` | File not found |

## Cache System

### How It Works

Every time you convert a PDF, `pdf2md` computes a **SHA256 hash of the raw file bytes**
and uses it as the cache key. This is content-addressed — the file name, path, and
modification time are irrelevant. If you rename `report.pdf` to `quarterly.pdf`, it's still
a cache hit.

### Cache Location

```
~/.cache/pdf2md/
```

### Cache Key Format

The cache filename encodes the hash, page range (if any), and quality mode:

```
<sha256>_quality=<mode>.md                          # Full document
<sha256>_pages=<range>_quality=<mode>.md            # With page filter
```

**Examples:**

```
a1b2c3...f0_quality=fast.md                         # Full doc, fast mode
a1b2c3...f0_pages=1-10_quality=fast.md              # Pages 1-10, fast mode
a1b2c3...f0_pages=1-3,7,10-12_quality=high.md      # Discontiguous pages, high mode
```

Page ranges in cache keys are normalized — consecutive pages are collapsed into ranges
(e.g., pages `[1,2,3,5,7,8,9]` become `1-3,5,7-9`).

### Cache Behavior

| Scenario | Behavior |
|----------|----------|
| Same file, same pages, same quality | **Cache hit** — instant return |
| Same file, different pages | **Cache miss** — separate cache entry |
| Same file, different quality | **Cache miss** — separate cache entry |
| File content changes (different SHA256) | **Cache miss** — new entry |
| File renamed/moved (same bytes) | **Cache hit** — content-addressed |
| `--force` flag | **Bypass** — re-converts and overwrites cache |
| Cache write fails | **Non-fatal** — logs warning, still outputs result |

## Security

`pdf2md` is designed to run safely in shared and automated environments. Here's what's
hardened and why.

### Cache Symlink Protection

Cache writes use `O_NOFOLLOW` to reject symlinks. This prevents a local attacker from
planting a symlink at the predicted cache path to trick the CLI into overwriting an
arbitrary file (e.g., `~/.ssh/authorized_keys`).

### File Permissions

| Resource | Mode | Why |
|----------|------|-----|
| `~/.cache/pdf2md/` (directory) | `0700` | Only the owner can list/create files |
| `~/.cache/pdf2md/*.md` (files) | `0600` | Only the owner can read/write cached content |

Permissions are set explicitly via `os.open()` / `os.makedirs()` — never relying on
the process umask.

### Path Traversal Prevention

Before every cache read/write, the resolved file path is validated to be a descendant of
the cache root directory. A cache key like `../../etc/passwd` is rejected.

### No Shell Injection

The `marker` library is imported as a Python module — never invoked via `shell=True`
subprocess. File paths are never interpolated into shell strings.

### File Size Limits

Input files are rejected **before parsing** if they exceed `--max-size` (default: 500 MB).
This protects against decompression bombs and oversized PDFs that could exhaust memory.

### Output Overwrite Protection

The `--output` flag refuses to overwrite an existing file unless `--force` is passed.

### Input Validation

Every input goes through four checks before any conversion begins:
1. File exists
2. Extension is `.pdf`
3. File size is within limit
4. File starts with `%PDF` magic bytes

> For the full security analysis (STRIDE + OWASP mapping), see
> [`.vtspec/changes/pdf2md-core/review.md`](.vtspec/changes/pdf2md-core/review.md).

## Development

### Setup

```bash
# Clone and install with dev dependencies
git clone https://github.com/pdf2md/pdf2md.git
cd pdf2md
uv sync --all-extras
```

This installs the package in editable mode with all extras (including `marker-pdf` for
high-quality mode) and dev dependencies (`pytest`, `pytest-cov`, `ruff`).

### Running Tests

```bash
# Run all tests with verbose output
uv run pytest -v

# Or use the Makefile shortcut
make test
```

### Code Quality

```bash
# Format code
uv run ruff format src tests
# or
make format

# Lint code
uv run ruff check src tests
# or
make lint

# Run everything (format + lint + test)
make check
```

### Project Structure

```
pdf2md/
├── src/pdf2md/           # Source package
│   ├── __init__.py       # Version string
│   ├── __main__.py       # python -m pdf2md entry point
│   ├── cli.py            # CLI arg parsing and orchestration
│   └── core/
│       ├── cache.py      # SHA256 content-addressed cache
│       ├── converter.py  # pymupdf4llm / marker dispatch
│       ├── logging.py    # Structured logging config
│       ├── pages.py      # Page range parsing and normalization
│       └── validator.py  # Input validation (exists, ext, size, magic)
├── tests/
│   ├── conftest.py       # Shared fixtures (sample PDFs, cache dir)
│   ├── fixtures/         # Test PDF files
│   ├── test_cache.py     # Cache read/write/key tests
│   ├── test_cli.py       # End-to-end CLI tests
│   ├── test_converter.py # Engine dispatch tests
│   ├── test_pages.py     # Page range parsing tests
│   ├── test_security.py  # Security hardening tests
│   └── test_validator.py # Input validation tests
├── pyproject.toml        # Project metadata, dependencies, tool config
├── Makefile              # Dev shortcuts (install, format, lint, test, check)
└── uv.lock               # Lockfile
```

## What It's Good For

- **AI agent pipelines** — Feed PDF content directly to LLMs without manual copy-paste.
- **Batch processing** — Convert a directory of PDFs in a script; the cache makes repeated runs fast.
- **Repeated conversions** — Edit your prompt, re-run — the PDF conversion is cached, so iteration is instant.
- **Security-sensitive environments** — Hardened cache, no shell injection, strict permissions.

## What It's NOT For

- **Not a PDF viewer** — It extracts text as markdown. No rendering, no GUI.
- **Doesn't extract images** — Markdown output is text-only. Images in the PDF are not preserved.
- **Not a web service** — It's a CLI tool. Wrap it in an API yourself if you need one.
- **Not for non-PDF formats** — Only `.pdf` files are accepted. No DOCX, PPTX, HTML, etc.

## Tech Stack

| Component | What | Why |
|-----------|------|-----|
| **Python 3.10+** | Runtime | Modern type hints, `match` statements |
| **pymupdf4llm** `0.0.17` | Fast conversion engine | No ML models, fast, lightweight |
| **PyMuPDF** `1.25.3` | PDF parsing library | Pinned to known-good version (security) |
| **marker-pdf** `>=1.0.0` | High-quality engine (optional) | ML-powered, handles complex tables/math |
| **hatchling** | Build backend | Modern, minimal Python build system |
| **pytest** | Testing | With `pytest-cov` for coverage |
| **ruff** | Linting + formatting | Fast, replaces flake8/isort/black |
| **uv** | Package manager | Fast, reproducible dependency resolution |

## License

MIT