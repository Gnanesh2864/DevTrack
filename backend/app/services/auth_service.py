"""Authentication, user profile, and refresh-token rotation service."""

import hashlib
import hmac
from typing import Any

from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    RateLimitError,
    UnauthorizedError,
    ValidationError,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_csrf_token,
    hash_password,
    hash_token,
    needs_rehash,
    utc_now,
    verify_password,
)
from app.database.redis import RedisManager
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    PasswordChangeRequest,
    UserLoginRequest,
    UserRegisterRequest,
    UserUpdateRequest,
)
from app.services.serializers import user_response, user_summary
from app.utils.helpers import sanitize_text

AVATAR_PALETTE = [
    "#4F46E5",  # indigo
    "#0891B2",  # cyan
    "#059669",  # emerald
    "#D97706",  # amber
    "#DC2626",  # red
    "#7C3AED",  # violet
    "#DB2777",  # pink
    "#2563EB",  # blue
]


def _pick_avatar_color(email: str) -> str:
    digest = hashlib.sha256(email.encode("utf-8")).digest()
    return AVATAR_PALETTE[digest[0] % len(AVATAR_PALETTE)]


class AuthService:
    def __init__(self, db: Database[dict[str, Any]], redis_mgr: RedisManager) -> None:
        self.db = db
        self.redis = redis_mgr
        self.repo = UserRepository(db)

    def _issue_session(self, user: dict[str, Any]) -> tuple[dict[str, Any], str, str]:
        user_id = str(user["_id"])
        access_token, expires_in = create_access_token(user_id=user_id, email=user["email"])
        raw_refresh, refresh_hash, refresh_exp = create_refresh_token(user_id=user_id)
        self.repo.store_refresh_token(user["_id"], refresh_hash, refresh_exp)
        csrf_token = generate_csrf_token()
        payload = {
            "access_token": access_token,
            "token_type": "bearer",
            "expires_in": expires_in,
            "csrf_token": csrf_token,
            "user": user_response(user),
        }
        return payload, raw_refresh, csrf_token

    def register(self, data: UserRegisterRequest) -> tuple[dict[str, Any], str, str]:
        now = utc_now()
        doc: dict[str, Any] = {
            "full_name": sanitize_text(data.full_name),
            "email": data.email.lower(),
            "password_hash": hash_password(data.password),
            "job_title": sanitize_text(data.job_title) if data.job_title else None,
            "avatar_color": _pick_avatar_color(data.email.lower()),
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
        try:
            user = self.repo.create(doc)
        except DuplicateKeyError as exc:
            raise ConflictError("An account with this email already exists") from exc

        return self._issue_session(user)

    def login(self, data: UserLoginRequest, client_ip: str = "unknown") -> tuple[dict[str, Any], str, str]:
        settings = get_settings()
        email = data.email.lower()
        rl_key = f"login:{client_ip}:{email}"
        allowed, _, retry_after = self.redis.check_rate_limit(
            key=rl_key,
            max_attempts=settings.login_rate_limit_max_attempts,
            window_seconds=settings.login_rate_limit_window_seconds,
        )
        if not allowed:
            raise RateLimitError(
                "Too many login attempts. Please wait before trying again.",
                retry_after=retry_after,
            )

        user = self.repo.find_by_email(email)
        if not user or not verify_password(data.password, user.get("password_hash", "")):
            raise UnauthorizedError("Invalid email or password", code="INVALID_CREDENTIALS")

        if not user.get("is_active", True):
            raise UnauthorizedError("Account is deactivated", code="ACCOUNT_DISABLED")

        # Upgrade hash parameters transparently if needed
        if needs_rehash(user["password_hash"]):
            self.repo.update(
                user["_id"],
                {"password_hash": hash_password(data.password), "updated_at": utc_now()},
            )

        # Clear failed login counter on successful login
        self.redis.reset_rate_limit(rl_key)
        return self._issue_session(user)

    def refresh(
        self,
        raw_refresh_token: str | None,
        csrf_cookie: str | None,
        csrf_header: str | None,
    ) -> tuple[dict[str, Any], str, str]:
        if not raw_refresh_token:
            raise UnauthorizedError("Refresh token missing", code="MISSING_REFRESH_TOKEN")

        if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
            raise UnauthorizedError("CSRF token validation failed", code="CSRF_INVALID")

        payload = decode_token(raw_refresh_token, expected_type="refresh")
        token_hash = hash_token(raw_refresh_token)
        stored_any = self.repo.find_refresh_token_by_hash(token_hash)
        if not stored_any:
            raise UnauthorizedError("Refresh token has been revoked or expired", code="REFRESH_REVOKED")

        # Refresh token reuse detection: revoke entire token family if a revoked token is replayed
        if stored_any.get("revoked", False):
            self.repo.revoke_all_user_tokens(ObjectId(payload["sub"]))
            raise UnauthorizedError(
                "Refresh token reuse detected. Please sign in again.",
                code="REFRESH_REUSE_DETECTED",
            )

        stored = self.repo.find_valid_refresh_token(token_hash, utc_now())
        if not stored:
            raise UnauthorizedError("Refresh token has been revoked or expired", code="REFRESH_REVOKED")

        user = self.repo.find_by_id(ObjectId(payload["sub"]))
        if not user or not user.get("is_active", True):
            raise UnauthorizedError("User account not found or deactivated")

        # Rotate refresh token (revoke old token immediately)
        self.repo.revoke_refresh_token(token_hash)
        return self._issue_session(user)

    def logout(self, raw_refresh_token: str | None) -> None:
        if raw_refresh_token:
            self.repo.revoke_refresh_token(hash_token(raw_refresh_token))

    def update_profile(self, user: dict[str, Any], data: UserUpdateRequest) -> dict[str, Any]:
        updates: dict[str, Any] = {}
        if data.full_name is not None:
            cleaned = sanitize_text(data.full_name)
            if len(cleaned) < 2:
                raise ValidationError("Full name must be at least 2 characters")
            updates["full_name"] = cleaned
        if data.job_title is not None:
            updates["job_title"] = sanitize_text(data.job_title) or None
        if data.avatar_color is not None:
            updates["avatar_color"] = data.avatar_color

        if not updates:
            return user_response(user)

        updates["updated_at"] = utc_now()
        updated = self.repo.update(user["_id"], updates)
        return user_response(updated or user)

    def change_password(self, user: dict[str, Any], data: PasswordChangeRequest) -> None:
        if not verify_password(data.current_password, user.get("password_hash", "")):
            raise UnauthorizedError("Current password is incorrect", code="INVALID_PASSWORD")
        if data.current_password == data.new_password:
            raise ValidationError("New password must be different from the current password")

        self.repo.update(
            user["_id"],
            {
                "password_hash": hash_password(data.new_password),
                "updated_at": utc_now(),
            },
        )
        # Invalidate all existing refresh tokens after password change
        self.repo.revoke_all_user_tokens(user["_id"])

    def search_users(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        docs = self.repo.search(query=query, limit=min(limit, 25))
        return [user_summary(doc) for doc in docs if doc]
