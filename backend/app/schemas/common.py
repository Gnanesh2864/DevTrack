"""Common Pydantic response schemas (pagination, message, health)."""

from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class MessageResponse(BaseModel):
    message: str


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int


class HealthResponse(BaseModel):
    status: str = Field(description="ok or degraded")
    mongodb: str
    redis: str
    version: str = "1.0.0"
