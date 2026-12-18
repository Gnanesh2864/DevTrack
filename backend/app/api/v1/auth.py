"""Authentication routes with HttpOnly refresh cookie and double-submit CSRF protection."""

from typing import Any

from fastapi import APIRouter, Depends, Request, Response, status
from pymongo.database import Database

from app.core.config import get_settings
from app.core.dependencies import RedisManager, get_current_user, get_database, get_redis
from app.schemas.auth import (
    AuthTokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import AuthService
from app.services.serializers import user_response

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _set_auth_cookies(response: Response, raw_refresh: str, csrf_token: str) -> None:
    settings = get_settings()
    max_age = settings.refresh_token_expire_days * 24 * 3600
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=raw_refresh,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age,
        path=f"{settings.api_v1_prefix}/auth",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,  # Readable by frontend for X-CSRF-Token double-submit header
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=max_age,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=f"{settings.api_v1_prefix}/auth",
    )
    response.delete_cookie(key=settings.csrf_cookie_name, path="/")


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: UserRegisterRequest,
    response: Response,
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> AuthTokenResponse:
    service = AuthService(db, redis_mgr)
    result, raw_refresh, csrf_token = service.register(payload)
    _set_auth_cookies(response, raw_refresh, csrf_token)
    return AuthTokenResponse(**result)


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: UserLoginRequest,
    request: Request,
    response: Response,
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> AuthTokenResponse:
    client_ip = request.client.host if request.client else "unknown"
    service = AuthService(db, redis_mgr)
    result, raw_refresh, csrf_token = service.login(payload, client_ip=client_ip)
    _set_auth_cookies(response, raw_refresh, csrf_token)
    return AuthTokenResponse(**result)


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh_token(
    request: Request,
    response: Response,
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> AuthTokenResponse:
    settings = get_settings()
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    csrf_cookie = request.cookies.get(settings.csrf_cookie_name)
    csrf_header = request.headers.get("X-CSRF-Token")
    service = AuthService(db, redis_mgr)
    result, new_refresh, new_csrf = service.refresh(raw_refresh, csrf_cookie, csrf_header)
    _set_auth_cookies(response, new_refresh, new_csrf)
    return AuthTokenResponse(**result)


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    response: Response,
    db: Database[dict[str, Any]] = Depends(get_database),
    redis_mgr: RedisManager = Depends(get_redis),
) -> MessageResponse:
    settings = get_settings()
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    service = AuthService(db, redis_mgr)
    service.logout(raw_refresh)
    _clear_auth_cookies(response)
    return MessageResponse(message="Logged out successfully")


@router.get("/me", response_model=UserResponse)
def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> UserResponse:
    return UserResponse(**user_response(current_user))
