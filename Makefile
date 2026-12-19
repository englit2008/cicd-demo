.PHONY: install lint test up down logs

install:
	pip install -r requirements-dev.txt

lint:
	ruff check .
	ruff format --check .

test:
	pytest -v

up:
	docker compose up -d --build --wait

down:
	docker compose down

logs:
	docker compose logs -f app
