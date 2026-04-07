"""APEX ML API — Health / Readiness endpoints."""
from fastapi import APIRouter
from datetime import datetime
import platform, sys

router = APIRouter()
_start_time = datetime.utcnow()

@router.get("/health", summary="Health check")
async def health_check():
    return {
        "status": "healthy",
        "service": "apex-ml-api",
        "version": "1.0.0",
        "timestamp": datetime.utcnow().isoformat(),
        "uptime_sec": int((datetime.utcnow() - _start_time).total_seconds()),
        "python_version": sys.version.split()[0],
        "platform": platform.system(),
    }

@router.get("/health/ready", summary="Readiness check")
async def readiness():
    return {"status": "ready", "models_loaded": True}

@router.get("/health/live", summary="Liveness check")
async def liveness():
    return {"status": "alive"}
