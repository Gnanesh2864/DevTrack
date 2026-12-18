# DevTrack Deployment Guide

This guide covers self-hosted deployment with Docker Compose, real MongoDB and Redis verification, TLS configuration, and environment hardening.

---

## 1. Prerequisites

- Docker Engine 24+ and Docker Compose v2
- Reverse proxy with TLS termination (Caddy, Traefik, or Nginx + Certbot) for internet-facing deployments
- Strong random `JWT_SECRET_KEY` (minimum 32 bytes):

```bash
openssl rand -hex 32
```

---

## 2. Production Environment Variables

Create a root `.env` file (never commit it to Git):

```env
APP_ENV=production
DEBUG=false
JWT_SECRET_KEY=<output-from-openssl-rand-hex-32>
MONGODB_URI=mongodb://mongodb:27017
MONGODB_DB_NAME=devtrack
REDIS_URL=redis://redis:6379/0
REDIS_CACHE_TTL_SECONDS=120
COOKIE_SECURE=true
COOKIE_SAMESITE=lax
CORS_ORIGINS=https://devtrack.example.com
ALLOW_DEMO_SEED=false
USE_IN_MEMORY_DB=false
```

> **Startup Safety Guard**: When `APP_ENV=production`, `Settings` refuses to boot if `JWT_SECRET_KEY` uses the dev default or is shorter than 32 characters, if `USE_IN_MEMORY_DB=true`, if `ALLOW_DEMO_SEED=true`, or if `CORS_ORIGINS` contains `*`.

---

## 3. Starting & Verifying Real Infrastructure with Docker Compose

```bash
cd devtrack

# Build and start MongoDB, Redis, FastAPI backend, and Nginx frontend
docker compose up --build -d

# Check container health
docker compose ps

# Verify backend reports both MongoDB and Redis connected
curl -s http://localhost:8000/api/v1/health | python3 -m json.tool
```

Expected response:
```json
{
  "status": "ok",
  "mongodb": "connected",
  "redis": "connected",
  "version": "1.0.0"
}
```

### Real Persistence & Redis Cache Verification Commands

```bash
# 1. Seed demo data (ONLY in non-production environments)
docker compose exec backend python -m scripts.seed

# 2. Verify MongoDB collections and indexes exist
docker compose exec mongodb mongosh devtrack --eval "db.getCollectionNames(); db.tasks.getIndexes();"

# 3. Inspect live Redis cache keys after opening /dashboard
docker compose exec redis redis-cli KEYS "dashboard:*"

# 4. Restart services and verify MongoDB persistence volume survives
docker compose restart mongodb redis backend
docker compose exec mongodb mongosh devtrack --eval "db.tasks.countDocuments()"
```

---

## 4. Backups & Operations

- **MongoDB Backup**:
  ```bash
  docker compose exec -T mongodb mongodump --db devtrack --archive > backup-$(date +%F).archive
  ```
- **MongoDB Restore**:
  ```bash
  docker compose exec -T mongodb mongorestore --archive --drop < backup-YYYY-MM-DD.archive
  ```
- **Logs**:
  ```bash
  docker compose logs -f backend
  docker compose logs -f frontend
  ```

---

## 5. Production Hardening Checklist

- [ ] TLS enabled in front of Nginx and `COOKIE_SECURE=true`.
- [ ] `JWT_SECRET_KEY` rotated via CSPRNG (`>= 32` chars).
- [ ] `ALLOW_DEMO_SEED=false` and demo accounts never created in production.
- [ ] MongoDB authentication enabled (`MONGO_INITDB_ROOT_USERNAME` / `MONGO_INITDB_ROOT_PASSWORD`) and port `27017` not exposed publicly.
- [ ] Redis `requirepass` configured and port `6379` not exposed publicly.
- [ ] Automated daily `mongodump` backups stored off-host.
- [ ] Log aggregation & uptime monitoring configured on `/api/v1/health`.
