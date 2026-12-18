"""Redis client wrapper with graceful degraded fallback for caching and rate limiting."""

import json
import logging
import threading
import time
from typing import Any

import redis
from redis.exceptions import RedisError

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class RedisManager:
    """Manages Redis connection, JSON caching, invalidation, and rate limiting.

    If Redis is temporarily unreachable, operations degrade gracefully without
    crashing application requests, while logging degraded status clearly.
    """

    def __init__(self) -> None:
        self.client: redis.Redis | None = None
        self.degraded: bool = False
        self._local_lock = threading.Lock()
        self._local_rate_limits: dict[str, tuple[int, float]] = {}

    def connect(self, client_override: Any = None) -> None:
        if client_override is not None:
            self.client = client_override
            self.degraded = False
            return

        settings = get_settings()
        try:
            client = redis.Redis.from_url(
                settings.redis_url,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
                health_check_interval=30,
            )
            client.ping()
            self.client = client
            self.degraded = False
            logger.info("Connected to Redis at %s", settings.redis_url)
        except Exception as exc:
            self.client = None
            self.degraded = True
            logger.warning(
                "Redis unavailable (%s). Operating in degraded mode without distributed cache.",
                exc,
            )

    def disconnect(self) -> None:
        if self.client is not None:
            try:
                self.client.close()
            except Exception:
                pass
        self.client = None

    def ping(self) -> bool:
        if self.client is None:
            return False
        try:
            res = bool(self.client.ping())
            self.degraded = not res
            return res
        except Exception:
            self.degraded = True
            return False

    def get_json(self, key: str) -> Any | None:
        if self.client is None:
            return None
        try:
            raw = self.client.get(key)
            if raw is None:
                return None
            return json.loads(raw)
        except (RedisError, TypeError, ValueError) as exc:
            self.degraded = True
            logger.warning("Redis GET failed for key '%s': %s", key, exc)
            return None

    def set_json(self, key: str, value: Any, ttl_seconds: int | None = None) -> bool:
        if self.client is None:
            return False
        ttl = ttl_seconds if ttl_seconds is not None else get_settings().redis_cache_ttl_seconds
        try:
            payload = json.dumps(value, default=str)
            self.client.setex(key, ttl, payload)
            return True
        except (RedisError, TypeError, ValueError) as exc:
            self.degraded = True
            logger.warning("Redis SETEX failed for key '%s': %s", key, exc)
            return False

    def delete(self, *keys: str) -> int:
        if self.client is None or not keys:
            return 0
        try:
            return int(self.client.delete(*keys))
        except RedisError as exc:
            self.degraded = True
            logger.warning("Redis DELETE failed: %s", exc)
            return 0

    def delete_pattern(self, pattern: str) -> int:
        """Delete all keys matching pattern using SCAN (never blocking KEYS)."""
        if self.client is None:
            return 0
        deleted = 0
        try:
            keys_batch = list(self.client.scan_iter(match=pattern, count=100))
            if keys_batch:
                deleted = int(self.client.delete(*keys_batch))
        except RedisError as exc:
            self.degraded = True
            logger.warning("Redis SCAN/DELETE failed for pattern '%s': %s", pattern, exc)
        return deleted

    def check_rate_limit(self, key: str, max_attempts: int, window_seconds: int) -> tuple[bool, int, int]:
        """Fixed-window rate limit check.

        Returns (allowed, remaining, retry_after_seconds).
        """
        redis_key = f"rl:{key}"
        if self.client is not None:
            try:
                pipe = self.client.pipeline()
                pipe.incr(redis_key)
                pipe.ttl(redis_key)
                count, ttl = pipe.execute()
                if ttl < 0:
                    self.client.expire(redis_key, window_seconds)
                    ttl = window_seconds
                allowed = int(count) <= max_attempts
                remaining = max(0, max_attempts - int(count))
                return allowed, remaining, max(1, int(ttl))
            except RedisError as exc:
                self.degraded = True
                logger.warning("Redis rate limit failed for '%s': %s. Using in-memory fallback.", key, exc)

        # In-memory fallback when Redis is unavailable (single-process only)
        now = time.monotonic()
        with self._local_lock:
            count, expires_at = self._local_rate_limits.get(redis_key, (0, 0.0))
            if now >= expires_at:
                count = 0
                expires_at = now + window_seconds
            count += 1
            self._local_rate_limits[redis_key] = (count, expires_at)
            retry_after = max(1, int(expires_at - now))
            allowed = count <= max_attempts
            remaining = max(0, max_attempts - count)
            return allowed, remaining, retry_after

    def reset_rate_limit(self, key: str) -> None:
        redis_key = f"rl:{key}"
        if self.client is not None:
            try:
                self.client.delete(redis_key)
            except RedisError:
                pass
        with self._local_lock:
            self._local_rate_limits.pop(redis_key, None)


redis_manager = RedisManager()


def get_redis() -> RedisManager:
    """FastAPI dependency returning active Redis manager."""
    return redis_manager
