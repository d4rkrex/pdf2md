# pdf2md

**Convert PDFs to Markdown that humans, LLMs, and coding agents can actually use.**

`pdf2md` is a Python CLI that turns `.pdf` files into clean Markdown, with a
content-addressed cache so repeated conversions are effectively instant. It ships
with a fast default engine for day-to-day work and an optional higher-fidelity
engine for trickier layouts, tables, and math.

## Key Features

- **Agent-friendly output**: emits Markdown to `stdout` by default, so it composes
  naturally with shells, scripts, and AI tooling.
- **Two conversion modes**: `fast` via `pymupdf4llm`, or `high` via `marker-pdf`.
- **SHA256 content-addressed caching**: the same PDF bytes yield the same cache hit,
  no matter the file name or location.
- **Selective extraction**: pull only the pages you need with `--pages`.
- **Safer file handling**: validates extension, file size, PDF magic bytes, and
  protects cache writes against symlink/path traversal issues.
- **Predictable CLI behavior**: refuses to overwrite existing output files unless
  `--force` is set.

## Table of Contents

- [Why This Exists](#why-this-exists)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Working with Agents](#working-with-agents)
- [Official Agent Skill](#official-agent-skill)
- [CLI Reference](#cli-reference)
- [How It Works](#how-it-works)
- [Architecture](#architecture)
- [Cache System](#cache-system)
- [Security Notes](#security-notes)
- [Troubleshooting](#troubleshooting)
- [Development](#development)
- [Good Fits and Non-Goals](#good-fits-and-non-goals)
- [Tech Stack](#tech-stack)
- [License](#license)

## Why This Exists

Most PDF extraction tools are either optimized for visual fidelity or for one-off
manual use. `pdf2md` is optimized for a different workflow:

1. **Extract text from a PDF**
2. **Turn it into Markdown**
3. **Feed that output into another tool, script, or agent**

That makes it especially useful when:

- you want to summarize a document with an LLM,
- a coding agent needs to read a spec or design doc,
- you need to repeatedly reprocess the same PDF without paying the extraction cost
  every time.

## Installation

### Prerequisites

- **Python 3.10+**
- **pip** or **[uv](https://docs.astral.sh/uv/)**

### Option 1: Install for everyday CLI use

This installs `pdf2md` into your user environment so you can run it from any
directory:

```bash
git clone https://github.com/pdf2md/pdf2md.git
cd pdf2md
python3 -m pip install --user --break-system-packages .
```

You can also use the included Make target:

```bash
make install
```

If your shell cannot find `pdf2md` afterward, add `~/.local/bin` to your `PATH`.

### Option 2: Install high-quality mode

High-quality mode uses `marker-pdf`, which is optional and heavier than the default
fast path.

```bash
python3 -m pip install --user --break-system-packages '.[high]'
```

Or:

```bash
make install-high
```

### Option 3: Repo-local development install

If you are contributing to the project or want an isolated repo-local environment:

```bash
uv sync
```

For all extras, including high-quality mode:

```bash
uv sync --all-extras
```

## Quick Start

### Basic conversion

Print Markdown to `stdout`:

```bash
pdf2md report.pdf
```

Write to a file instead:

```bash
pdf2md report.pdf --output report.md
```

Extract only a subset of pages:

```bash
pdf2md report.pdf --pages 1-10 --output summary.md
pdf2md report.pdf --pages 1-3,7,10-12 --output excerpt.md
```

Use the high-quality engine:

```bash
pdf2md report.pdf --quality high --output report.md
```

Force a fresh conversion and overwrite the target output file:

```bash
pdf2md report.pdf --force --output report.md
```

See operational logs on `stderr`:

```bash
pdf2md report.pdf --verbose --output report.md
```

Run through the module entry point:

```bash
python -m pdf2md report.pdf
```

### Typical usage patterns

For **humans**, saving to a file is usually easier:

```bash
pdf2md report.pdf --output /tmp/report.md
```

For **scripts and agents**, the default `stdout` behavior is often ideal:

```bash
pdf2md report.pdf | llm "Summarize this document"
```

Copy to clipboard on Linux/Wayland:

```bash
pdf2md report.pdf | wl-copy
```

## Working with Agents

`pdf2md` is intentionally shaped to work well in agent workflows.

### Why `stdout` by default?

Because it makes the tool easy to compose:

- shell pipelines,
- temporary command substitution,
- agent capture of command output,
- follow-up processing without intermediate files.

### Recommended agent workflow

For smaller PDFs, an agent can capture the Markdown directly:

```bash
pdf2md /path/to/document.pdf
```

For larger PDFs, writing to a temporary file is usually cleaner:

```bash
pdf2md /path/to/document.pdf --output /tmp/document.md
```

Then the agent reads `/tmp/document.md` and analyzes it.

### Optional: register a skill in your agent

Installing the CLI globally makes the binary available. It does **not** automatically
teach a fresh coding-agent session when to use it.

If your agent supports skills, a good follow-up step is to install or register a
`pdf2md` skill so future sessions can discover the tool and invoke it deliberately
for PDF-reading tasks.

## Official Agent Skill

This repository includes an official agent skill definition in:

```text
skills/pdf2md/SKILL.md
```

The skill is written in English so it can be reused across environments and teams.
It documents:

- when an agent should reach for `pdf2md`,
- preferred invocation patterns,
- single-file and batch conversion workflows,
- practical guidance for `stdout` vs `--output`.

If your agent supports repository-backed or manually installed skills, use this file
as the canonical `pdf2md` skill definition.

## CLI Reference

### Arguments and flags

| Flag | Short | Type | Default | Description |
|------|-------|------|---------|-------------|
| `input` | — | positional | required | Path to the input PDF file |
| `--output` | `-o` | string | stdout | Write Markdown to a file instead of stdout |
| `--pages` | `-p` | string | all pages | Page range such as `1-10`, `3`, or `2-5,8` |
| `--quality` | `-q` | choice | `fast` | `fast` uses `pymupdf4llm`, `high` uses `marker-pdf` |
| `--force` | `-f` | flag | off | Bypass cache and allow overwriting output/cache entries |
| `--max-size` | — | integer | `524288000` | Maximum PDF size in bytes before parsing |
| `--verbose` | `-v` | flag | off | Emit structured logs to stderr |
| `--version` | — | flag | — | Print version and exit |

### Page range syntax

| Format | Meaning | Example |
|--------|---------|---------|
| `N` | Single page | `--pages 5` |
| `N-M` | Inclusive range | `--pages 1-10` |
| `N-M,X` | Range plus single page | `--pages 1-5,8` |
| `N-M,X-Y` | Multiple ranges | `--pages 1-3,7,10-12` |

All page numbers are **1-based**. Duplicate pages are removed and the final page set is
sorted before conversion and cache-key generation.

### Exit codes

| Code | Meaning |
|------|---------|
| `0` | Success |
| `1` | Validation error, unsupported format, import failure, output overwrite refusal, or other runtime error |
| `2` | Input file not found |

## How It Works

The CLI follows a small, deterministic pipeline:

1. **Validate the input file**
   - file exists,
   - extension is `.pdf`,
   - size is under `--max-size`,
   - header begins with `%PDF`.
2. **Compute a SHA256 hash** of the raw file bytes.
3. **Build a cache key** from the hash, requested page range, and quality mode.
4. **Check the cache** unless `--force` was supplied.
5. **Convert the PDF** on cache miss.
6. **Write the result** to cache.
7. **Emit the Markdown** to stdout or to `--output`.

### Pipeline diagram

```text
PDF -> validate -> hash -> cache lookup -> convert on miss -> cache write -> stdout/file
```

### Conversion engines

#### `fast` mode

- Uses `pymupdf4llm`
- No ML model loading
- Best for quick extraction and agent workflows

#### `high` mode

- Uses `marker-pdf`
- Better for complex formatting, tables, and math-heavy PDFs
- Optional dependency, loaded only when requested

## Architecture

### Package layout

```text
src/pdf2md/
├── __init__.py          # Package version
├── __main__.py          # python -m pdf2md
├── cli.py               # Argument parsing and orchestration
└── core/
    ├── cache.py         # Content-addressed cache and secure file handling
    ├── converter.py     # fast/high conversion dispatch
    ├── logging.py       # Structured stderr logging
    ├── pages.py         # Page-range parsing and normalization
    └── validator.py     # Input validation
```

### Responsibilities by module

| Module | Responsibility |
|--------|----------------|
| `pdf2md.cli` | parse CLI flags, orchestrate validation/cache/conversion/output |
| `pdf2md.core.validator` | enforce file existence, extension, size, and PDF magic-byte checks |
| `pdf2md.core.pages` | parse and normalize page ranges |
| `pdf2md.core.cache` | compute SHA256 hashes, build cache keys, and manage secure cache reads/writes |
| `pdf2md.core.converter` | lazy-load and dispatch to `pymupdf4llm` or `marker-pdf` |
| `pdf2md.core.logging` | configure verbose operational logging to stderr |

### Request flow inside the CLI

```text
argv
  -> argparse parser
  -> configure logging
  -> validate input
  -> parse pages
  -> validate output target
  -> compute hash
  -> build cache key
  -> read cache
  -> convert on miss
  -> write cache
  -> print or save markdown
```

## Cache System

The cache is content-addressed, not path-addressed.

That means these files produce the **same cache hit** if their contents are identical:

- `/docs/spec.pdf`
- `/tmp/spec.pdf`
- `/home/user/renamed-spec.pdf`

### Cache location

```text
~/.cache/pdf2md/
```

### Cache key format

```text
<sha256>_quality=<mode>.md
<sha256>_pages=<normalized-range>_quality=<mode>.md
```

Examples:

```text
a1b2c3..._quality=fast.md
a1b2c3..._pages=1-10_quality=fast.md
a1b2c3..._pages=1-3,7,10-12_quality=high.md
```

### Cache behavior summary

| Scenario | Result |
|----------|--------|
| Same bytes, same pages, same quality | cache hit |
| Same bytes, different page range | cache miss |
| Same bytes, different quality | cache miss |
| File renamed or moved | cache hit |
| `--force` used | bypass cache and regenerate |

## Security Notes

`pdf2md` includes a few defensive behaviors because it is meant to be safe in
shared and automated environments.

### Input validation

Before conversion starts, the CLI checks:

1. the file exists,
2. the extension is `.pdf`,
3. the size is within the configured limit,
4. the first bytes match `%PDF`.

### Cache hardening

- cache directory is created with mode `0700`,
- cache files are written with mode `0600`,
- `O_NOFOLLOW` is used during cache writes to reject symlinks,
- resolved cache paths are checked to ensure they stay under the cache root.

### Output overwrite protection

If `--output` points to an existing file, the CLI refuses to overwrite it unless
`--force` is provided.

### Logging behavior

Verbose mode logs operational details such as:

- input path,
- page selection,
- hash,
- cache key,
- cache hit/miss,
- engine choice.

It does **not** log extracted document contents.

## Troubleshooting

### `pdf2md: command not found`

The binary was likely installed into `~/.local/bin`, but your shell does not include
that directory in `PATH`.

Check:

```bash
ls ~/.local/bin/pdf2md
```

Then add `~/.local/bin` to your shell profile.

### `No module named 'pymupdf4llm'`

You are probably invoking a `pdf2md` binary from a different Python environment than
the one where the package was installed.

Preferred fixes:

```bash
python3 -m pip install --user --break-system-packages .
pdf2md file.pdf
```

Or, for repo-local usage:

```bash
uv sync
uv run pdf2md file.pdf
```

### `marker-pdf is required for high-quality mode`

Install the optional dependency set:

```bash
python3 -m pip install --user --break-system-packages '.[high]'
```

Or:

```bash
make install-high
```

### Output file already exists

If you supplied `--output` and the file already exists, rerun with `--force` only if
you intentionally want to replace it:

```bash
pdf2md file.pdf --output result.md --force
```

### File rejected as invalid PDF

This can happen when:

- the extension is not `.pdf`,
- the file is not actually a PDF,
- the file is corrupted,
- the file exceeds `--max-size`.

## Development

### Install development dependencies

```bash
uv sync --all-extras
```

### Available commands

| Command | Description |
|---------|-------------|
| `make install` | install the CLI in the user environment |
| `make install-high` | install the CLI plus `high` extras |
| `make format` | format source and tests with Ruff |
| `make lint` | run Ruff checks |
| `make test` | run the test suite |
| `make check` | format, lint, and test |

Equivalent direct commands:

```bash
uv run ruff format src tests
uv run ruff check src tests
uv run pytest -v
```

### Test layout

```text
tests/
├── conftest.py
├── fixtures/
│   ├── sample.pdf
│   ├── corrupt.pdf
│   └── document.docx
├── test_cache.py
├── test_cli.py
├── test_converter.py
├── test_pages.py
├── test_security.py
└── test_validator.py
```

## Good Fits and Non-Goals

### Good fits

- feeding PDFs into LLM or agent workflows,
- repeated extraction of the same source documents,
- scripted document processing pipelines,
- converting subsets of large PDFs for focused analysis.

### Non-goals

- preserving embedded images,
- acting as a PDF viewer,
- converting non-PDF formats like `.docx` or `.pptx`,
- running as a hosted web service out of the box.

## Tech Stack

| Component | Version / Role |
|-----------|-----------------|
| Python | 3.10+ runtime |
| `pymupdf4llm` | fast PDF-to-Markdown extraction |
| `pymupdf` | underlying PDF processing |
| `marker-pdf` | optional high-fidelity extraction |
| `pytest` | test runner |
| `ruff` | formatting and linting |
| `uv` | fast dependency/environment management |
| `hatchling` | build backend |

## License

MIT
