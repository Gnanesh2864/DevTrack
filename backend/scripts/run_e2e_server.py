"""Local QA / Playwright E2E server launcher.

Starts the real DevTrack FastAPI app via Uvicorn with in-memory mongomock and
fakeredis ONLY when local MongoDB/Redis daemons are unavailable (e.g. macOS
without Docker). Never used in production deployments.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("APP_ENV", "development")
os.environ.setdefault("USE_IN_MEMORY_DB", "true")
os.environ.setdefault("ALLOW_DEMO_SEED", "true")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("LOGIN_RATE_LIMIT_MAX_ATTEMPTS", "50")
os.environ.setdefault("API_RATE_LIMIT_MAX_REQUESTS", "1000")

import fakeredis  # noqa: E402
import uvicorn  # noqa: E402

from app.database.mongodb import mongo_manager  # noqa: E402
from app.database.redis import redis_manager  # noqa: E402
from app.main import app  # noqa: E402
from scripts.seed import seed_database  # noqa: E402


def main() -> None:
    mongo_manager.connect()
    redis_manager.connect(client_override=fakeredis.FakeRedis(decode_responses=True))
    seed_database()
    port = int(os.environ.get("PORT", "8000"))
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
