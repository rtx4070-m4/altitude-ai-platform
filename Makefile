.PHONY: all help setup up down backend frontend ml-server db-migrate db-seed train test build clean

help:
	@echo "APEX Health AI Platform"
	@echo "  make up           Start all Docker services"
	@echo "  make down         Stop all services"
	@echo "  make db-migrate   Run SQL migrations"
	@echo "  make db-seed      Load synthetic data"
	@echo "  make train        Train ML models"
	@echo "  make test         Run all tests"
	@echo "  make build        Build all services"

up:
	docker-compose up -d

down:
	docker-compose down

db-migrate:
	psql $$(DATABASE_URL) -f database/migrations/001_initial_schema.sql
	psql $$(DATABASE_URL) -f database/migrations/002_clinical_tables.sql
	psql $$(DATABASE_URL) -f database/migrations/003_ml_tables.sql
	psql $$(DATABASE_URL) -f database/migrations/004_federated_tables.sql

db-seed:
	python database/seeds/generate_synthetic_data.py

train:
	python scripts/run_training.py --config ml/python/config/base.yaml

test:
	cd ml/python && pytest tests/ -v
	cd backend/rust-gateway && cargo test
	cd frontend/dashboard && npm test -- --watchAll=false

build:
	cd backend/rust-gateway && cargo build --release
	cd frontend/dashboard && npm run build

frontend:
	bash scripts/start_frontend.sh

backend:
	bash scripts/run_backend.sh
