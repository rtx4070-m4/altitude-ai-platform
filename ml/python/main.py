"""
APEX Health AI - Python ML Service
FastAPI service for federated learning, inference, and multi-omics analysis
"""
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from contextlib import asynccontextmanager
import uvicorn
import logging
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response
import time

from config import settings
from routers import inference, federated, omics, training, health

logger = logging.getLogger(__name__)

# Prometheus metrics
REQUEST_COUNT = Counter('apex_ml_requests_total', 'Total ML requests', ['endpoint', 'method', 'status'])
REQUEST_LATENCY = Histogram('apex_ml_request_duration_seconds', 'ML request latency', ['endpoint'])

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan - startup/shutdown"""
    logger.info("APEX ML Service starting up...")
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"Models directory: {settings.models_dir}")
    # Initialize model registry
    from models.model_registry import ModelRegistry
    app.state.model_registry = ModelRegistry()
    await app.state.model_registry.load_models()
    logger.info("Model registry initialized")
    yield
    logger.info("APEX ML Service shutting down...")

app = FastAPI(
    title="APEX Health AI - ML Service",
    description="""
    ## Machine Learning Service for APEX Health AI Platform
    
    This service provides:
    - **Federated Learning**: Privacy-preserving distributed training with differential privacy
    - **AMS Risk Prediction**: Real-time acute mountain sickness risk scoring
    - **Multi-Omics Analysis**: Genomics, transcriptomics, proteomics integration
    - **Altitude Adaptation**: Prediction of physiological adaptation capabilities
    - **Training Pipeline**: Automated model training and evaluation
    """,
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Include routers
app.include_router(health.router, tags=["Health"])
app.include_router(inference.router, prefix="/api/v1", tags=["Inference"])
app.include_router(federated.router, prefix="/api/v1/federated", tags=["Federated Learning"])
app.include_router(omics.router, prefix="/api/v1/omics", tags=["Multi-Omics"])
app.include_router(training.router, prefix="/api/v1/training", tags=["Training"])

@app.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.port,
        reload=settings.debug,
        workers=settings.workers,
        log_level="info",
    )
