"""Versioned public API. Feature routers are added to `api_router` as they are built."""

from fastapi import APIRouter

api_router = APIRouter(prefix="/api/v1")
