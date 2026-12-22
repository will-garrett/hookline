.PHONY: install install-web dev demo test build docker-up docker-down migrate lint typecheck

install:
	python -m pip install -U pip
	python -m pip install -e ".[dev]"

install-web:
	cd web && npm ci || npm install

dev:
	hookline migrate || true
	hookline serve --reload --host 127.0.0.1 --port 8000

demo:
	hookline brief --niche "Starfinder actual play tips" --fixture fixtures/sample_niche --out output/demo
	hookline watch --niche "Starfinder actual play tips" --baseline fixtures/sample_niche --fixture fixtures/sample_niche_delta --out output/watch

test:
	pytest -v

build:
	cd web && npm ci && npm run typecheck && npm run build
	python -m pip install -e .
	hookline brief --niche "Starfinder actual play tips" --fixture fixtures/sample_niche --out output/demo

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down

migrate:
	hookline migrate

lint:
	ruff check src tests || true

typecheck:
	cd web && npm run typecheck
