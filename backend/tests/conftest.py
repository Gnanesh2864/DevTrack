"""Pytest fixtures using isolated mongomock DB and fakeredis instance."""

import os
from collections.abc import Generator
from typing import Any

import fakeredis
import mongomock
import pytest
from fastapi.testclient import TestClient

os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET_KEY"] = "test-secret-key-at-least-32-characters-long"
os.environ["COOKIE_SECURE"] = "false"
os.environ["LOGIN_RATE_LIMIT_MAX_ATTEMPTS"] = "5"
os.environ["LOGIN_RATE_LIMIT_WINDOW_SECONDS"] = "60"

from app.core.config import get_settings  # noqa: E402
from app.database.mongodb import mongo_manager  # noqa: E402
from app.database.redis import redis_manager  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    get_settings.cache_clear()
    mock_mongo = mongomock.MongoClient(tz_aware=True)
    mock_redis = fakeredis.FakeRedis(decode_responses=True)

    mongo_manager.connect(client_override=mock_mongo, db_name_override="devtrack_test")
    redis_manager.connect(client_override=mock_redis)

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    mongo_manager.disconnect()
    redis_manager.disconnect()


def register_user(
    client: TestClient,
    email: str,
    password: str = "StrongPass1!",
    full_name: str = "Test User",
) -> dict[str, Any]:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert res.status_code == 201, res.text
    return res.json()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
