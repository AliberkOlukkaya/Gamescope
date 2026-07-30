# GameScope Intelligence Platform

GameScope is a modular full-stack foundation for a future game data, trends, pricing, and intelligence platform.

## Current development status

The project currently provides the full-stack foundation plus Steam catalogue ingestion,
canonical game normalization, PostgreSQL persistence, migrations, and automated tests.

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

## Steam catalogue synchronization

The backend fetches the game-only Steam Store catalogue from
`https://api.steampowered.com/IStoreService/GetAppList/v1/`, maps the source payload to GameScope's canonical game
contract, and upserts records by `(source, external_id)`. The partner API call requires
a Steam Web API key and must only be made by the backend.

Add your key to the ignored root `.env` file (never commit the real value):

```dotenv
STEAM_API_KEY=your_steam_web_api_key
```

`.env.example` intentionally contains an empty `STEAM_API_KEY=` placeholder. The
application and non-Steam endpoints can start without a key; only a Steam sync request
returns a configuration error while the key is missing.

Apply the database migration, then trigger a synchronization:

```powershell
Set-Location backend
alembic upgrade head
Invoke-RestMethod -Method Post http://localhost:8000/api/v1/games/sync/steam
```

The response reports the received, normalized, and saved record counts. Empty names,
invalid application IDs, and duplicate Steam IDs are removed during normalization.
The client requests only games, excludes DLC/software/video/hardware, and follows
Steam's `last_appid` continuation cursor until all pages have been retrieved.

## RAWG enrichment

RAWG enrichment processes Steam games sequentially in small batches. Add the key to
the ignored root `.env` file:

```dotenv
RAWG_API_KEY=your_rawg_api_key
```

Apply migrations and enrich the next batch (25 games by default):

```powershell
Set-Location backend
alembic upgrade head
Invoke-RestMethod -Method Post "http://localhost:8000/api/v1/games/enrich/rawg?batch_size=25"
Invoke-RestMethod "http://localhost:8000/api/v1/games?page=1&page_size=25&search=Portal&source=steam"
```

Automatic matching requires a high confidence score and a clear margin over the
second candidate. Ambiguous candidates are stored as `review_needed`; weak or empty
results are stored as `unmatched`. RAWG metadata is stored once per RAWG ID.

## Steam price history

Steam Store prices are collected by country and stored as timestamped observations.
The default country is Turkey; override it in the ignored root `.env` when needed:

```dotenv
STEAM_COUNTRY_CODE=TR
STEAM_PRICE_TIMEOUT_SECONDS=20
STEAM_PRICE_MAX_RETRIES=2
STEAM_PRICE_RETRY_DELAY_SECONDS=0.5
```

Price amounts are stored exactly as Steam returns them: integer minor currency units
(for example, `579` means USD 5.79 when the returned currency is `USD`). Free games
have zero prices and a nullable currency because Steam does not return a currency for
them. A new history row is written only when a price field changes.

```powershell
Invoke-RestMethod -Method Post "http://localhost:8000/api/v1/games/collect/prices?limit=25&batch_size=5&country_code=TR"
Invoke-RestMethod "http://localhost:8000/api/v1/games/GAME_UUID/price-history?page=1&page_size=25&order=asc"
```

## Steam concurrent player history

The backend uses Steam's official
`ISteamUserStats/GetNumberOfCurrentPlayers/v1/` method for valid Steam app IDs.
Each successful observation updates the game's latest count and adds a timestamped
history row. Zero is valid. Recent observations are skipped unless `force=true`.

```dotenv
PLAYER_COUNT_MIN_INTERVAL_MINUTES=15
STEAM_PLAYER_TIMEOUT_SECONDS=20
STEAM_PLAYER_MAX_RETRIES=2
STEAM_PLAYER_RETRY_DELAY_SECONDS=0.5
```

```powershell
Invoke-RestMethod -Method Post "http://localhost:8000/api/v1/games/collect/player-counts?limit=25&batch_size=5&offset=0&force=false"
Invoke-RestMethod "http://localhost:8000/api/v1/games/GAME_UUID/player-history?page=1&page_size=25&order=desc"
```

## Game discovery interface

The Next.js discovery page reads the real paginated game catalogue and keeps
search, filters, sorting, and pagination in the URL. Open a card to view the
stored RAWG metadata, latest Steam price, and latest concurrent-player count.

```powershell
docker compose up -d --build
Start-Process http://localhost:3000
```

The catalogue API supports `genre`, `platform`, price bounds, free/discounted
flags, minimum RAWG rating, release year, source, and sorting. The detail route
is `GET /api/v1/games/{game_id}`.
