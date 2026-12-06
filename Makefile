.PHONY: setup test test-property test-adversarial test-regression test-phase-c lint typecheck demo benchmark benchmark-quick stress run stop restart logs clean dashboard run-local-api run-local-frontend

UV := uv

setup:
	$(UV) sync --frozen
	cd frontend && npm ci

test:
	$(UV) run pytest -v

test-property:
	$(UV) run pytest -v tests/property tests/unit/test_property_based.py

test-adversarial:
	$(UV) run pytest -v tests/adversarial tests/metamorphic

test-regression:
	$(UV) run pytest -v tests/regression

test-phase-c:
	$(UV) run pytest -v tests/integration/test_phase_c_redis_langgraph.py

lint:
	$(UV) run ruff check src tests

typecheck:
	$(UV) run mypy src

demo:
	$(UV) run python -m watchtower.cli demo

benchmark:
	$(UV) run python -m watchtower.cli benchmark --calls 100000

benchmark-quick:
	$(UV) run python -m watchtower.cli benchmark --profile quick

stress:
	$(UV) run python -m watchtower.cli benchmark --profile stress

run:
	docker compose up --build -d
	@echo "Waiting for API health..."
	@until curl -sf http://localhost:8000/health > /dev/null; do sleep 2; done
	@echo "Running end-to-end synthetic sample evaluation..."
	@curl -sf -X POST http://localhost:8000/api/v1/demo/run | head -c 400
	@echo ""
	@echo "WatchTower is ready: Frontend http://localhost:5173 | API http://localhost:8000/docs"

stop:
	docker compose down

restart:
	docker compose down && docker compose up --build -d

logs:
	docker compose logs -f

clean:
	docker compose down -v
	rm -rf .pytest_cache .mypy_cache .ruff_cache

dashboard:
	cd frontend && npm run dev

run-local-api:
	WatchTower_DATABASE_URL=sqlite+aiosqlite:///./watchtower_local.db WatchTower_REDIS_URL=memory:// $(UV) run uvicorn watchtower.main:app --host 0.0.0.0 --port 8000

run-local-frontend:
	cd frontend && npm run dev
