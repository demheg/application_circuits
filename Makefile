PY := .venv/bin/python

.PHONY: setup check lint format typecheck test test-e2e clean

setup:
	python3 -m venv .venv
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -e ".[dev]"
	.venv/bin/pre-commit install

check: lint typecheck test

lint:
	.venv/bin/ruff format --check .
	.venv/bin/ruff check .

format:
	.venv/bin/ruff format .
	.venv/bin/ruff check --fix .

typecheck:
	.venv/bin/mypy src/

test:
	$(PY) -m pytest -m "not e2e"

test-e2e:
	$(PY) -m pytest -m e2e

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} +
