PY ?= .venv/bin/python
PYTHON ?= python3

.PHONY: install run test test-frontend lint experiment docker-up docker-down docker-test

install:
	test -x "$(PY)" || $(PYTHON) -m venv .venv
	$(PY) -m pip install -e '.[dev]'

run:
	$(PY) -m uvicorn splayviz.api:app --app-dir backend --reload --port 8000

test:
	$(PY) -m pytest -q

test-frontend:
	node --test frontend/tests/*.test.mjs

lint:
	$(PY) -m ruff check backend

experiment:        # bảng + biểu đồ cho báo cáo
	$(PY) backend/scripts/experiment.py report

docker-up:
	docker compose up -d

docker-down:
	docker compose down

docker-test:
	docker compose run --rm test
