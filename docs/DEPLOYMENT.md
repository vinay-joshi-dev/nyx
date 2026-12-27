# Nyx Deployment Guide

Nyx can be deployed either as a unified Docker Compose stack or with frontend and backend services hosted independently.

## 1. Unified Docker Compose Deployment
```bash
cp .env.example .env
# Edit .env with strong JWT_SECRET_KEY, APP_ENCRYPTION_KEY, and optional provider keys
docker compose up --build -d
```

## 2. Independent Production Deployment

### Backend (`services/api`) & Worker
Deploy the FastAPI service (`uvicorn app.main:app --host 0.0.0.0 --port 8000`) and background worker (`python -m app.workers.runner`) to Cloud Run, Fly.io, ECS, or Railway:
- Provision **PostgreSQL 16+** with the `pgvector` extension enabled (`CREATE EXTENSION vector;`).
- Provision **Redis 7+** for job queueing and SSE Pub/Sub fan-out across replicas.
- Run database migrations before starting traffic:
  ```bash
  alembic upgrade head
  ```
- Set `CORS_ORIGINS` to your production frontend origin (e.g. `["https://nyx.yourdomain.com"]`).

### Frontend (`apps/web`)
Deploy the Next.js App Router application to Vercel, Cloud Run, or a Node 22 container:
- Set `NEXT_PUBLIC_API_URL` to your deployed FastAPI base URL.
- Build and run:
  ```bash
  npm ci
  npm run build
  npm run start
  ```
