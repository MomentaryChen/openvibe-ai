# openvibe-ai

> **An Open-Source, Context-Aware Decision Engine for Urban Life (Eat, Drink, Play).**

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](#license)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](#contributing)
[![Built with Gemini](https://img.shields.io/badge/Built%20with-Gemini%201.5%20Flash-4285F4.svg)](#tech-stack)
[![Multi-LLM Failover](https://img.shields.io/badge/LLM-Failover%20Ready-black.svg)](#core-features)

`openvibe-ai` transforms fuzzy human intent into high-confidence city decisions.  
From "rainy, tired, and need comfort food" to 1-3 actionable, map-ready suggestions in seconds.

## Core Features

### 1) Vibe Parsing Engine
- Converts messy, emotional, human language into structured decision signals.
- Understands real-world context such as overtime fatigue, bad weather, or social mood.
- Uses prompt-driven recommendation logic with strict output constraints.

### 2) Multi-LLM Failover Architecture
- Intelligent routing across Gemini and OpenAI with fallback-first execution.
- Timeout-safe provider switching for resilient recommendation delivery.
- Built for near-zero downtime under provider instability and transient API failures.

### 3) Geo-Bounded DB Query
- Uses indexed latitude/longitude bounding-box prefiltering in PostgreSQL.
- Combines fast coarse filtering with precise distance calculation (Haversine formula).
- Filters large Taiwan government Open Data candidate pools with sub-second query performance.

### 4) Immersive UI/UX
- Minimal black aesthetic with glassmorphism vibe-card interactions.
- "Choice paralysis" friendly UX: concise, confidence-scored recommendation cards.
- Built-in Google Maps preview + deep link for instant navigation.

## Tech Stack

- **Monorepo**: `pnpm` workspaces (`apps/`, `packages/`, `docs/`)
- **Frontend**: Next.js 14, React 18, TypeScript, Tailwind CSS
- **Backend**: FastAPI (Python 3.11+), Uvicorn
- **AI Layer**: Gemini 1.5 Flash + OpenAI (failover-enabled provider abstraction)
- **Data Layer**: PostgreSQL + geospatial bounding-box filtering + Haversine distance ranking
- **Data Source**: Taiwan public Open Data (restaurant POIs)
- **Mapping**: Google Maps embed + external navigation links

## Monorepo Structure

```text
openvibe-ai/
├─ apps/
│  ├─ web/                      # Next.js 14 consumer frontend
│  └─ admin/                    # Next.js 14 internal ops console
├─ packages/
│  ├─ ai-engine/                # FastAPI + multi-LLM routing/failover
│  │  ├─ providers/             # Gemini / OpenAI provider adapters
│  │  └─ prompts/               # Prompt files (no hardcoded system prompts)
│  └─ database/
│     ├─ crawler/               # Open Data ingestion scripts
│     └─ db.py                  # PostgreSQL connection + schema init
├─ docs/
├─ .env.example
└─ README.md
```

## Data + Request Flow

```mermaid
flowchart LR
    A[User Input: mood + weather + location] --> B[Next.js Web App]
    B --> C[FastAPI /api/v1/recommend]
    C --> D[PostgreSQL Geo Filter<br/>Bounding Box + Haversine]
    D --> E[Candidate POI Pool]
    E --> F[Primary LLM: Gemini]
    F -->|timeout/error| G[Failover LLM: OpenAI]
    F --> H[1-3 Recommendations]
    G --> H
    H --> I[Vibe Cards + Google Maps]
```

## Getting Started

### 1) Prerequisites
- Node.js 18+
- `pnpm` 8+
- Python 3.11+
- PostgreSQL 16+ (local install or Docker)

### 2) Install Dependencies

```bash
# from repository root
pnpm install

# Python environment for FastAPI backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 3) Configure Environment Variables

Create `.env` from the template:

```bash
copy .env.example .env
```

Set at least:
- `GEMINI_API_KEY`
- `OPENAI_API_KEY`
- `GOOGLE_MAPS_API_KEY` (optional; Google road distance/duration — enable **Distance Matrix API**, set Cloud Console **daily quota**, and tune `GOOGLE_MAPS_*_LIMIT` in `.env` to stay in free credit)
- `DATABASE_URL` (example: `postgresql://openvibe:openvibe@localhost:5432/openvibe`)
- `HOST` (default `0.0.0.0`)
- `PORT` (default `8000`)
- `NO_FAILOVER` (`false` to enable automatic failover)

Start PostgreSQL locally (example with Docker):

```bash
docker run --name openvibe-postgres -e POSTGRES_USER=openvibe -e POSTGRES_PASSWORD=openvibe -e POSTGRES_DB=openvibe -p 5432:5432 -d postgres:16-alpine
```

### 4) Ingest Taiwan Open Data into PostgreSQL

```bash
venv\Scripts\python packages/database/crawler/import_open_data.py
```

This initializes PostgreSQL tables and imports POIs from Taiwan Tourism V1.0 open data:

- **EATS** — `restaurant_C_f.json` (restaurants)
- **ENTERTAINMENT** — `activity_C_f.json` (tourism activities; same `Name` / `Py` / `Px` schema)

Override URLs in `.env` via `OPEN_DATA_EATS_URL` and `OPEN_DATA_ENTERTAINMENT_URL`. A full sync replaces all rows in `pois` (EATS + ENTERTAINMENT).

Verify after import:

- Admin dashboard **ENTERTAINMENT** count > 0
- `GET /api/v1/admin/entertainment/status` → `dataset_ready: true`
- Recommend API with `category: ENTERTAINMENT` near Taipei coordinates

Note: bulk scenic-spot JSON is not published on `XMLReleaseALL_public`; the default ENTERTAINMENT source is the activities dataset. V1.0 open data is scheduled for deprecation in 2026 — plan a V2.1 migration later.

### 5) Run Backend + Frontend

Open two terminals from repository root:

```bash
# Terminal A: FastAPI backend
venv\Scripts\python -m uvicorn main:app --reload --app-dir "d:/projects/openvibe-ai/packages/ai-engine"
```

```bash
# Terminal B: Next.js frontend
pnpm --dir apps/web dev
```

Then visit:
- Frontend: `http://localhost:3000`
- Backend API: `http://127.0.0.1:8000`

### 6) Enable LINE UX Optimizations (Rich Menu + Location Cache)

`apps/line-bot/main.py` now supports:
- Rich menu based one-tap location sharing (via LINE `location` action)
- Flex card with a native **分享目前位置** button (`location` action) in chat — opens LINE map picker and pushes coordinates to the bot
- Smart location cache by LINE `user_id` in PostgreSQL (`line_location_cache` table) with in-memory L1 and TTL (`LINE_LOCATION_CACHE_TTL_SECONDS`, default 7200 = 2 hours)

Location cache flow (續攤場景):
1. 20:00 user shares location in Xinyi → cached in PostgreSQL
2. 22:00 user sends text only: `想去微醺放鬆的 Bar`
3. Bot resolves cached coordinates (still within TTL) and calls ai-engine directly
4. User gets recommendations without re-sharing location

One-time rich menu bootstrap (creates full-width `location` action menu for all users):

```bash
pip install -r apps/line-bot/requirements.txt
venv\Scripts\python apps/line-bot/setup-rich-menu.py
```

The script:
- Creates a default banner image when `apps/line-bot/rich-menu-default.png` is missing
- Uploads the image and binds the menu as the bot default
- Replaces older menus named `openvibe-location-menu` on re-run

User flow after setup:
1. Tap bottom rich menu `📍 一鍵鎖定目前位置`, **or** tap the in-chat Flex button `📍 分享目前位置` (also triggered by sending `分享位置` / `定位`)
2. LINE opens the map picker → tap `傳送` / `分享此位置`
3. Bot caches coordinates (2h TTL) and asks for mood text
4. Send mood text → receive Flex recommendation cards and in-chat location pins

#### Local dev with ngrok (single URL via nginx gateway)

Docker Compose includes an **nginx gateway** that routes one port to all services:

| Path | Service |
|------|---------|
| `/` | Next.js frontend |
| `/api/*` | ai-engine |
| `/callback` | LINE webhook |

```bash
# Start stack (Postgres + backend + frontend + line-bot + gateway on port 8088)
# Restarts gateway after build so nginx does not keep stale container IPs.
./scripts/dev-up.sh   # or: .\scripts\dev-up.ps1

# One ngrok tunnel is enough
ngrok http 8088
```

Set in `.env` (use your ngrok HTTPS origin):

```env
PUBLIC_GATEWAY_PORT=8088
NEXT_PUBLIC_API_URL=
```

Rebuild after changing `NEXT_PUBLIC_*`: `./scripts/dev-up.sh` (or `.\scripts\dev-up.ps1`)

LINE Developers:

- **Messaging API Webhook**: `https://<ngrok-host>/callback`

Verify: `https://<ngrok-host>/` → Next.js (200), not 404.

### Admin console (internal ops)

Set `ADMIN_API_KEY` in `.env` (see `.env.example`). Admin UI is **not** exposed via the nginx gateway (local dev only for now). Admin API remains on ai-engine at `/api/v1/admin/*` when the backend is reachable.

The admin app (`apps/admin`, base path `/admin`) is a **Traditional Chinese** internal ops console: grouped sidebar navigation, actionable dashboard, safe POI import, merged cache tabs, and power-user shortcuts—without reading raw JSON for routine tasks.

Local dev:

```bash
# Terminal C: admin UI
pnpm --dir apps/admin dev
```

Visit `http://localhost:3001/admin/login` and sign in with the same value as `ADMIN_API_KEY` in the repo root `.env`.

Configure `apps/admin/.env.local`:

- Docker: `ADMIN_BACKEND_URL=http://127.0.0.1:8088` (nginx gateway)
- Local uvicorn only: `ADMIN_BACKEND_URL=http://127.0.0.1:8000`

The UI calls the backend through a **server-side proxy** at `/admin/api/proxy/v1/admin/*` (see `apps/admin/app/api/proxy/[...path]/route.ts`), so the browser never needs CORS or a public backend URL.

Restart `docker compose ... backend` (or uvicorn) after changing `ADMIN_API_KEY`, then restart `pnpm --dir apps/admin dev`.

**Navigation (sidebar groups)**

| Group | Pages |
|-------|--------|
| 總覽 | Dashboard (`/`), Recommendation logs (`/recommendations`) |
| 資料 | POI list/edit (`/pois`), Import (`/import`) |
| 快取 | Semantic + LINE location (`/cache?tab=semantic\|line`) |
| 進階 | Recommend debug (`/tools/recommend`), Prompts (`/prompts`), Settings (`/settings`) |

Legacy URLs redirect: `/admin/debug/recommend` → `/tools/recommend`; `/admin/cache/semantic` and `/admin/cache/line-location` → `/cache?tab=…`.

**Common workflows**

1. **Dashboard** — Check overall status (可推薦 / 部分異常 / 無法推薦), ENTERTAINMENT count, and alert actions.
2. **Import** — Run **Dry-run** first; for a full sync, confirm by typing `IMPORT`. Running jobs poll `GET /import-runs/{id}` every 2s until success or failed.
3. **POI** — Search/filter list; click a name for the side drawer; full edit at `/pois/{id}`. Tags use chip input on create/edit.
4. **Recommendation logs** — Review every `/api/v1/recommend` call (Web, LINE, Admin debug): status, source, mood, POI results; filter by status/category/source.
5. **Recommend debug** — Form sections (context / location / advanced); summary cards plus collapsible JSON for engineers.
6. **Third-party limits** — Settings → configure Google Maps Distance Matrix quotas and per-LLM daily call caps (stored in PostgreSQL `third_party_limits_config`; usage in `third_party_usage_daily` / `third_party_usage_monthly`).

Clients may send `X-Client-Source: web` or `line` on recommend requests; unknown sources are stored as `api`. Admin debug uses `admin_debug`.

**Build**

```bash
pnpm --filter @openvibe/admin build
```

On Windows, `output: "standalone"` may hit symlink `EPERM`; production builds in Docker/Linux are fine.

Optional config file: copy `infra/dev/ngrok.example.yml` → `infra/dev/ngrok.yml` (gitignored), then `ngrok start gateway --config infra/dev/ngrok.yml`.

## Future Roadmap

### Short Term
- Expand `ENTERTAINMENT` ingestion pipeline for Taiwan real-world datasets:
  indoor rainy-day alternatives, leisure venues, and nightlife scenarios.

### Mid Term
- Launch `apps/line-bot/` for mobile-first, chat-native, always-available recommendations.

### Long Term
- Introduce semantic caching for lower latency and lower token cost.
- Add B2B monetization integrations with ticketing/travel partners (e.g., Klook, KKday).

## Contributing

Contributions are welcome from builders, designers, and data nerds.

1. Fork the repo
2. Create a feature branch
3. Open a pull request with clear context and screenshots/logs where relevant

## License

MIT License.
