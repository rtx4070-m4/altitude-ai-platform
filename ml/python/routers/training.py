"""Training pipeline management endpoints"""
from fastapi import APIRouter, BackgroundTasks
from pydantic import BaseModel
from typing import Optional, Dict
import uuid
from datetime import datetime
import asyncio

router = APIRouter()

jobs: Dict[str, dict] = {}

class TrainingConfig(BaseModel):
    model_type: str = "ams_risk"
    epochs: int = 100
    batch_size: int = 32
    learning_rate: float = 0.001
    optimizer: str = "adam"
    use_federated: bool = False
    use_differential_privacy: bool = True
    privacy_epsilon: float = 1.0
    dataset_version: str = "v1.0"

@router.post("/start")
async def start_training(config: TrainingConfig, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "id": job_id, "status": "RUNNING", "config": config.dict(),
        "started_at": datetime.utcnow().isoformat(), "progress": 0, "metrics": {}
    }
    background_tasks.add_task(simulate_training, job_id, config.epochs)
    return {"job_id": job_id, "status": "STARTED"}

async def simulate_training(job_id: str, epochs: int):
    import random, math
    for epoch in range(1, epochs + 1):
        await asyncio.sleep(0.1)
        progress = epoch / epochs
        loss = 2.3 * math.exp(-0.05 * epoch) + 0.12 + random.gauss(0, 0.02)
        acc = min(0.98, 0.5 + 0.48 * (1 - math.exp(-0.06 * epoch)))
        jobs[job_id].update({"progress": round(progress, 3), "metrics": {"loss": round(loss,4), "accuracy": round(acc,4), "epoch": epoch}})
    jobs[job_id]["status"] = "COMPLETED"

@router.get("/jobs")
async def list_jobs():
    return {"jobs": list(jobs.values())}

@router.get("/jobs/{job_id}")
async def get_job(job_id: str):
    if job_id not in jobs:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Job not found")
    return jobs[job_id]
