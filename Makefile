.PHONY: setup api ui demo test lint benchmark clean

setup:
	uv sync --all-groups
	cd ui && npm install

api:
	uv run uvicorn evalstudio.api:app --reload --port 8000

ui:
	cd ui && npm run dev

demo:
	uv run python scripts/demo.py

test:
	uv run pytest

lint:
	uv run ruff check .

benchmark:
	uv run python scripts/demo.py

clean:
	rm -rf .venv ui/node_modules ui/dist .pytest_cache .ruff_cache evalstudio.db
