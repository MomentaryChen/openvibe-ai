# Infrastructure Quick Start

## Start Full Stack (Build + Run)

From the repository root, run:

```bash
docker-compose -f infra/dev/docker-compose.yml up --build
```

This command builds and starts (via nginx `gateway` on `${PUBLIC_GATEWAY_PORT:-8088}`):

- `frontend` at `/`
- `backend` API at `/api/*`
- `line-bot` webhook at `/callback`

## View Container Logs

Stream logs for all services:

```bash
docker-compose -f infra/dev/docker-compose.yml logs -f
```

Stream logs for one service only:

```bash
docker-compose -f infra/dev/docker-compose.yml logs -f backend
docker-compose -f infra/dev/docker-compose.yml logs -f frontend
```

## Stop Services

```bash
docker-compose -f infra/dev/docker-compose.yml down
```
