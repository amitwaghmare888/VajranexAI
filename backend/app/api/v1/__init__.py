"""Versioned public API. Feature routers are added to `api_router` as they are built."""

from fastapi import APIRouter

from app.api.v1.routers import (
    auth,
    campaigns,
    cases,
    claims,
    dashboard,
    entities,
    evaluation,
    evidence,
    graph,
    investigations,
    quick_check,
    watchlist,
    workspace,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(campaigns.router)
api_router.include_router(cases.router)
api_router.include_router(claims.router)
api_router.include_router(dashboard.router)
api_router.include_router(entities.router)
api_router.include_router(evaluation.router)
api_router.include_router(evidence.router)
api_router.include_router(graph.router)
api_router.include_router(investigations.router)
api_router.include_router(quick_check.router)
api_router.include_router(watchlist.router)
api_router.include_router(workspace.router)
