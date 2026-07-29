# GameScope Intelligence Platform

GameScope is a modular full-stack foundation for a future game data, trends, pricing, and intelligence platform.

## Current development status

The project is currently **foundation only (v0.1.0)**. It provides application structure, configuration, database connectivity, health monitoring, a responsive landing page, tests, and local container orchestration. No game data or product features are included yet.

## Technology stack

- Backend: Python, FastAPI, SQLAlchemy 2.x (async), asyncpg, Pydantic Settings, Alembic, Pytest
- Frontend: Next.js 16 App Router, React 19, TypeScript, Tailwind CSS 4, ESLint
- Infrastructure: PostgreSQL 17, Docker, Docker Compose

## Project structure

```text
.
├── backend/          # FastAPI application, migrations, and tests
├── frontend/         # Next.js application
├── docker-compose.yml
├── .env.example
└── README.md
```

## Prerequisites

- Docker Desktop with Docker Compose (recommended)
- Or Python 3.13+, Node.js 24+, npm, and PostgreSQL 17 for local execution

## Environment setup

Copy the safe template before running the stack:

```powershell
Copy-Item .env.example .env
```

Review `.env` for your environment. It is ignored by Git. The values in `.env.example` are development-only examples and are not production secrets.

## Docker setup and how to run

```powershell
docker compose up --build
```

Stop the services with `docker compose down`. Add `-v` only when you intentionally want to remove persistent development database data.

## Available URLs

- Frontend: http://localhost:3000
- Backend: http://localhost:8000
- Swagger: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health: http://localhost:8000/api/v1/health

## Health checks

The health endpoint reports the application name, version, API health, and actual PostgreSQL connectivity. Docker Compose also waits for PostgreSQL and the backend to become healthy before starting dependent services.

```powershell
Invoke-RestMethod http://localhost:8000/api/v1/health
docker compose ps
```

## Running backend tests

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:DATABASE_URL='postgresql+asyncpg://gamescope:gamescope_dev_password@localhost:5432/gamescope'
python -m pytest
Set-Location ..
```

## Local frontend checks

```powershell
Set-Location frontend
npm install
npm run lint
npm run typecheck
npm run build
Set-Location ..
```

## Current scope

This release deliberately contains no Steam or RAWG integration, game models or collection, authentication, user system, Redis, Celery, AI, recommendations, analytics, dashboards, or price history.

## Planned next step

Define the first game-domain data model and source integration after the foundation has been reviewed and accepted.

