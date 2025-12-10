.PHONY: help up down logs test build clean kafka-topics

# Default target
help:
	@echo "S(ID) Intuitive Decision System - Available Commands"
	@echo ""
	@echo "Infrastructure:"
	@echo "  make up              Start all services"
	@echo "  make up-infra        Start infrastructure only (kafka, postgres, neo4j, redis)"
	@echo "  make down            Stop all services"
	@echo "  make logs            Follow all service logs"
	@echo "  make logs-<service>  Follow specific service logs (e.g., make logs-fusion_engine)"
	@echo ""
	@echo "Development:"
	@echo "  make build           Build all service images"
	@echo "  make build-<service> Build specific service image"
	@echo "  make test            Run all tests"
	@echo "  make test-<service>  Run tests for specific service"
	@echo "  make lint            Run linting on all services"
	@echo ""
	@echo "Utilities:"
	@echo "  make kafka-topics    Create Kafka topics"
	@echo "  make clean           Remove all containers and volumes"
	@echo "  make shell-<service> Open shell in service container"
	@echo ""

# Infrastructure
up:
	docker compose up -d

up-infra:
	docker compose up -d zookeeper kafka postgres neo4j redis

down:
	docker compose down

logs:
	docker compose logs -f

logs-%:
	docker compose logs -f $*

# Build
build:
	docker compose build

build-%:
	docker compose build $*

# Testing
test:
	@echo "Running all tests..."
	@for service in ingestion preprocessing truth_validation ai_scoring biometrics fusion_engine; do \
		echo "Testing $$service..."; \
		docker compose exec $$service pytest tests/ -v || true; \
	done

test-%:
	docker compose exec $* pytest tests/ -v

# Linting
lint:
	@echo "Running linting..."
	@for service in ingestion preprocessing truth_validation ai_scoring biometrics fusion_engine; do \
		echo "Linting $$service..."; \
		docker compose exec $$service ruff check src/ || true; \
	done

# Kafka Topics
kafka-topics:
	docker compose exec kafka kafka-topics --create --if-not-exists --bootstrap-server localhost:9092 --topic sid.data.ingested --partitions 3 --replication-factor 1
	docker compose exec kafka kafka-topics --create --if-not-exists --bootstrap-server localhost:9092 --topic sid.data.processed --partitions 3 --replication-factor 1
	docker compose exec kafka kafka-topics --create --if-not-exists --bootstrap-server localhost:9092 --topic sid.truth.validated --partitions 3 --replication-factor 1
	docker compose exec kafka kafka-topics --create --if-not-exists --bootstrap-server localhost:9092 --topic sid.ai.scored --partitions 3 --replication-factor 1
	docker compose exec kafka kafka-topics --create --if-not-exists --bootstrap-server localhost:9092 --topic sid.analyst.scored --partitions 3 --replication-factor 1
	docker compose exec kafka kafka-topics --create --if-not-exists --bootstrap-server localhost:9092 --topic sid.biometric.updated --partitions 1 --replication-factor 1
	docker compose exec kafka kafka-topics --create --if-not-exists --bootstrap-server localhost:9092 --topic sid.decision.fused --partitions 3 --replication-factor 1
	@echo "Kafka topics created successfully"

# Cleanup
clean:
	docker compose down -v --remove-orphans
	docker system prune -f

# Shell access
shell-%:
	docker compose exec $* /bin/bash
