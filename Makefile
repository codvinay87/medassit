.PHONY: up down seed ingest test secrets-check demo-scenario

up:
	docker compose up -d

down:
	docker compose down

seed:
	cd backend && if command -v uv >/dev/null 2>&1; then uv run python ../scripts/seed.py; else .venv/bin/python ../scripts/seed.py; fi

ingest:
	cd backend && if command -v uv >/dev/null 2>&1; then uv run python -m app.rag.ingest; else .venv/bin/python -m app.rag.ingest; fi

reindex:
	cd backend && if command -v uv >/dev/null 2>&1; then uv run python -m app.rag.reindex; else .venv/bin/python -m app.rag.reindex; fi

test:
	bash scripts/run-tests.sh

secrets-check:
	@command -v gitleaks >/dev/null 2>&1 || (echo "gitleaks not installed — see docs/MANUAL-STEPS.md step 9" >&2; exit 1)
	gitleaks detect --source .

demo-scenario:
	@echo "demo-scenario: implemented in M9"