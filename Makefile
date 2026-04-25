.PHONY: install install-high format lint test check

install:
	python3 -m pip install --user --break-system-packages .

install-high:
	python3 -m pip install --user --break-system-packages '.[high]'

format:
	uv run ruff format src tests

lint:
	uv run ruff check src tests

test:
	uv run pytest -v

check: format lint test
