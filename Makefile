.PHONY: dev start lint format typecheck check

dev:
	uv run uvicorn examples.demo.main:app --reload

start:
	uv run uvicorn examples.demo.main:app

lint:
	uv run ruff check .

format:
	uv run ruff format .

typecheck:
	uv run ty check

check:
	uv run ruff check .
	uv run ruff format --check .
	uv run ty check
