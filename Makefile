.PHONY: help up down logs ps test-backend lint-backend typecheck-backend test-frontend clean

help:
	@echo "ChainShield AI local development commands"
	@echo "  make up              Build and start the local stack"
	@echo "  make down            Stop containers (keep data)"
	@echo "  make logs            Follow service logs"
	@echo "  make ps              Show service status"
	@echo "  make test-backend    Run backend tests"

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f --tail=200

ps:
	docker compose ps

test-backend:
	cd backend && python -m pytest -q

lint-backend:
	cd backend && ruff check app tests

typecheck-backend:
	cd backend && mypy app

test-frontend:
	cd frontend && npm run typecheck

clean:
	docker compose down --remove-orphans
