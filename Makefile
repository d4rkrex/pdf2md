.PHONY: install format lint test check

install:
	uv sync --all-extras

format:
	uv run ruff format src tests

lint:
	uv run ruff check src tests

test:
	uv run pytest -v

check: format lint test
