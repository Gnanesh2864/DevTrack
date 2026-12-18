# DevTrack — Test Results Summary

**Last full regression run**: 2026-12-19 (against final source state)

| Test Suite | Total | Passed | Failed | Skipped | Status | Execution Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Backend `pytest` | 20 | 20 | 0 | 0 | **PASS** | `1.76s` (`mongomock` + `fakeredis`; incl. JWT expiry/tamper, concurrency, 21-endpoint IDOR, RBAC matrix, Redis TTL/cache/invalidation, cascade counter cleanup) |
| Frontend `vitest` | 8 | 8 | 0 | 0 | **PASS** | `1.15s` (`jsdom` + React Testing Library) |
| TypeScript (`tsc --noEmit`) | 1 | 1 | 0 | N/A | **PASS** | `0` type errors |
| Production Build (`vite build`) | 1 | 1 | 0 | N/A | **PASS** | `1.58s`; `0` chunk-size warnings; main shell `252.51 kB` (`78.42 kB` gzip) |
| Playwright Browser E2E (Chrome) | 3 specs (Workflows A–I) | 3 | 0 | 0 | **PASS** | `16.7s`; HTML report saved to `frontend/playwright-report/index.html`; 7 screenshots in `docs/screenshots/` |
| Real MongoDB Integration | 0 | 0 | 0 | 0 | **BLOCKED (ENV)** | `mongod` and `docker` not installed on this macOS host |
| Real Redis Integration | 0 | 0 | 0 | 0 | **BLOCKED (ENV)** | `redis-server` and `docker` not installed on this macOS host |
| Docker Compose Validation | 1 (YAML/static) | 1 | 0 | 0 | **PARTIAL** | `docker-compose.yml` YAML parsed cleanly (`mongodb`, `redis`, `backend`, `frontend`); live `docker compose up --build` NOT executed (Docker not installed) |
| CI Workflow Validation | 1 (YAML/static) | 1 | 0 | 0 | **PASS (static)** | `.github/workflows/ci.yml` valid YAML (`backend-tests`, `frontend-checks`, `playwright-e2e`, `docker-build`) |
| Python `pip check` & `compileall` | 1 | 1 | 0 | N/A | **PASS** | `No broken requirements found.` |
| Frontend `npm audit` | 3 advisories | 0 fixed | 3 dev-only | N/A | **WARN** | `vitest` (critical), `tinypool` (critical), `@vitest/mocker` (moderate) — **dev-only**; `0` production runtime vulnerabilities |
