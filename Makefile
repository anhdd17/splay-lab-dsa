PY ?= .venv/bin/python

.PHONY: install run test lint experiment docker-up docker-down docker-test

install:
	python3 -m venv .venv && $(PY) -m pip install -e '.[dev]'

run:
	$(PY) -m uvicorn splayviz.api:app --reload --port 8000

test:
	$(PY) -m pytest -q

lint:
	$(PY) -m ruff check src tests

experiment:        # bảng + biểu đồ cho báo cáo
	$(PY) scripts/experiment.py report

docker-up:
	docker compose up -d

docker-down:
	docker compose down

docker-test:
	docker compose run --rm test
