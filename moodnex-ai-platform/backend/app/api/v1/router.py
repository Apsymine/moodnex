from fastapi import APIRouter

from app.api.v1.endpoints import auth, dashboard, insights, integrations, locations

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["dashboard"])
api_router.include_router(insights.router, prefix="/insights", tags=["insights"])
api_router.include_router(integrations.router, prefix="/integrations", tags=["integrations"])
api_router.include_router(locations.router, prefix="/locations", tags=["locations"])


@api_router.get("/health")
def healthcheck() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "moodnex-backend",
        "version": "v1",
    }
