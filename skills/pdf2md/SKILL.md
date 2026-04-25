---
name: pdf2md
description: >
  Convert PDF files to Markdown for LLM and coding-agent consumption using the
  pdf2md CLI. Use when the user asks to read, convert, summarize, or analyze a
  PDF document, or when a workflow needs PDF content as text.
---

# pdf2md — PDF to Markdown for Agents

Convert PDF files into Markdown that agents can read, search, summarize, and
pass into follow-up tools.

## When to Use

- A user asks you to read or analyze a PDF
- You need to extract text from a `.pdf` file
- You want to turn a PDF into Markdown before summarization
- You need a batch workflow that converts many PDFs into `.md` files

## Preferred Invocation

Use the simplest available option in this order:

### 1. If `pdf2md` is already on `PATH`

```bash
pdf2md /path/to/file.pdf
```

### 2. If you are working from a cloned `pdf2md` repository

```bash
cd /path/to/pdf2md
uv run pdf2md /path/to/file.pdf
```

### 3. If a project-specific virtual environment is already activated

```bash
pdf2md /path/to/file.pdf
```

Avoid hardcoding machine-specific virtualenv paths in agent workflows unless the
user explicitly wants that.

## Common Usage

### Print Markdown to stdout

```bash
pdf2md /path/to/file.pdf
```

### Save to a file

```bash
pdf2md /path/to/file.pdf --output /tmp/result.md
```

### Extract specific pages

```bash
pdf2md /path/to/file.pdf --pages 1-10
pdf2md /path/to/file.pdf --pages 1-5,8,12-15
```

### Use high-quality mode

```bash
pdf2md /path/to/file.pdf --quality high
```

### Force re-conversion

```bash
pdf2md /path/to/file.pdf --force
```

## Recommended Agent Workflow

### For small PDFs

Capture the Markdown directly:

```bash
pdf2md /path/to/document.pdf
```

### For large PDFs

Prefer writing to a temporary file:

```bash
pdf2md /path/to/document.pdf --output /tmp/document.md
```

Then read `/tmp/document.md` with the appropriate file-reading tool.

## Batch Conversion Example

Use `OUTPUT_DIR` as an example destination name. Users can replace it with
`output/`, `markdown/`, `mds/`, or any other directory they prefer.

```bash
INPUT_DIR="/path/to/pdfs"
OUTPUT_DIR="/path/to/output"
mkdir -p "$OUTPUT_DIR"

find "$INPUT_DIR" -maxdepth 1 -type f -iname '*.pdf' | sort | while read -r pdf; do
  base=$(basename "$pdf" .pdf)
  pdf2md "$pdf" --output "$OUTPUT_DIR/$base.md" --force
done
```

## CLI Flags Reference

| Flag | Short | Default | Description |
|------|-------|---------|-------------|
| `--output` | `-o` | stdout | Write Markdown to a file instead of stdout |
| `--pages` | `-p` | all pages | Extract only a page range |
| `--quality` | `-q` | `fast` | `fast` or `high` |
| `--force` | `-f` | off | Bypass cache and allow overwriting existing output/cache entries |
| `--max-size` | — | 500 MB | Reject oversized PDFs before parsing |
| `--verbose` | `-v` | off | Emit operational logs to stderr |

## Notes

- Repeated conversions of the same PDF are fast because `pdf2md` uses a SHA256
  content-addressed cache
- Cache entries vary by file content, page range, and quality mode
- Output is text-only Markdown; embedded images are not extracted
- `--quality high` requires the optional `marker-pdf` dependency
- Large or batch conversions may show progress output, so saving to files is
  often cleaner than capturing everything from stdout
