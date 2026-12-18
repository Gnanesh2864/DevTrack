"""HTTP security headers, request ID, and basic API rate-limit middleware."""

import re
import uuid
from typing import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings
from app.database.redis import redis_manager


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adds standard hardening headers and correlation ID to every response."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        raw_req_id = request.headers.get("X-Request-ID", "")
        request_id = (
            raw_req_id
            if raw_req_id and len(raw_req_id) <= 64 and re.fullmatch(r"[A-Za-z0-9._-]+", raw_req_id)
            else uuid.uuid4().hex
        )
        request.state.request_id = request_id

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if get_settings().is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Applies a generous per-IP API rate limit across /api/ endpoints using Redis."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        settings = get_settings()
        if path.startswith(settings.api_v1_prefix) and not path.endswith("/health"):
            client_ip = request.client.host if request.client else "unknown"
            allowed, remaining, retry_after = redis_manager.check_rate_limit(
                key=f"api:{client_ip}",
                max_attempts=settings.api_rate_limit_max_requests,
                window_seconds=settings.api_rate_limit_window_seconds,
            )
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": {
                            "code": "RATE_LIMITED",
                            "message": "Too many requests. Please slow down.",
                            "details": {"retry_after": retry_after},
                        }
                    },
                    headers={"Retry-After": str(retry_after)},
                )
            response = await call_next(request)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            return response

        return await call_next(request)
