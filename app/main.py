from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.dev import router as dev_router
from app.api.jobs import router as jobs_router
from app.api.users import router as users_router
from app.api.websocket import router as websocket_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name)

if settings.cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(auth_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")
app.include_router(websocket_router, prefix="/api/v1")

if settings.environment == "local":
    app.include_router(users_router, prefix="/api/v1")

if settings.environment != "production":
    app.include_router(dev_router, prefix="/api/v1")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
