"""APEX Health AI Platform — ML API (FastAPI application)."""
from __future__ import annotations
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator
import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from loguru import logger
from api.routers import predictions, training, federated, simulation, analytics, health
from api.core.config import settings

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator:
    logger.info("APEX ML API starting...")
    from api.core.model_registry import ModelRegistry
    await ModelRegistry.load_champion_models()
    logger.info("Champion models loaded")
    yield
    logger.info("APEX ML API shutdown")

def create_application() -> FastAPI:
    app = FastAPI(
        title="APEX Health AI — ML API",
        description="Multi-omics risk prediction, federated learning, and physiological simulation.",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs", redoc_url="/redoc",
    )
    app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS,
                       allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    @app.middleware("http")
    async def add_timing(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Process-Time"] = f"{time.perf_counter()-start:.4f}"
        return response

    @app.exception_handler(ValueError)
    async def value_error(request: Request, exc: ValueError):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(Exception)
    async def generic_error(request: Request, exc: Exception):
        logger.exception(f"Unhandled: {exc}")
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    app.include_router(health.router,       tags=["Health"])
    app.include_router(predictions.router,  prefix="/api/v1", tags=["Predictions"])
    app.include_router(training.router,     prefix="/api/v1", tags=["Training"])
    app.include_router(federated.router,    prefix="/api/v1", tags=["Federated Learning"])
    app.include_router(simulation.router,   prefix="/api/v1", tags=["Simulation"])
    app.include_router(analytics.router,    prefix="/api/v1", tags=["Analytics"])
    return app

app = create_application()

if __name__ == "__main__":
    uvicorn.run("api.main:app", host="0.0.0.0", port=8001, reload=settings.DEBUG, log_level="info")
