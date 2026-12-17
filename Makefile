.PHONY: install migrate seed run worker test lint fmt clean

PY ?= python

install:
	$(PY) -m pip install -r requirements.txt

migrate:
	$(PY) -m app.core.migrate

seed:
	$(PY) -m app.seed

run:
	$(PY) -m uvicorn app.main:app --reload

worker:
	$(PY) -m app.jobs.worker

test:
	$(PY) -m pytest

lint:
	$(PY) -m ruff check .

fmt:
	$(PY) -m ruff format . && $(PY) -m ruff check --fix .

clean:
	rm -f ledgerly.db
