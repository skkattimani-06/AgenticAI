"""
Application entrypoint.

Run locally:
    uvicorn app.main:app --reload

Run via Docker:
    docker compose up
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import agents, auth, calendar, dashboard, emails
from app.core.config import settings
from app.core.logging import logger
from app.db.base import Base
from app.db.session import engine
from app.utils.exceptions import AppError


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting AI Email Assistant in {settings.APP_ENV} mode")
    async with engine.begin() as conn:
        # In production, use Alembic migrations instead of create_all.
        await conn.run_sync(Base.metadata.create_all)
    yield
    logger.info("Shutting down AI Email Assistant")


app = FastAPI(
    title="AI Email Assistant",
    description="An autonomous, multi-agent email assistant built with FastAPI + LangGraph.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:8501"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    logger.error(f"Unhandled AppError on {request.url.path}: {exc}")
    return JSONResponse(status_code=500, content={"detail": str(exc)})


app.include_router(auth.router)
app.include_router(emails.router)
app.include_router(agents.router)
app.include_router(dashboard.router)
app.include_router(calendar.router)


@app.get("/health")
async def health_check():
    return {"status": "ok", "env": settings.APP_ENV}
