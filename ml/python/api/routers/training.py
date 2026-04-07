"""
APEX ML API — Training Router
Model training job management endpoints.
"""
from __future__ import annotations
import asyncio, uuid as uuid_module, sys, os, time
from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from loguru import logger
from pydantic import BaseModel, Field
from api.core.auth import get_current_user, require_role

router = APIRouter()

class TrainingRequest(BaseModel):
    model_name:     str   = Field(..., min_length=3, max_length=100)
    epochs:         int   = Field(100, ge=1, le=1000)
    batch_size:     int   = Field(64,  ge=8, le=512)
    learning_rate:  float = Field(1e-3, ge=1e-6, le=1.0)
    dropout:        float = Field(0.15, ge=0.0, le=0.8)
    patience:       int   = Field(15,  ge=1, le=100)
    n_patients:     int   = Field(500, ge=50, le=10000)
    use_federated:  bool  = False

_jobs: Dict[str, Dict[str, Any]] = {}

@router.post("/models/train", summary="Start model training job")
async def start_training(
    request: TrainingRequest,
    background_tasks: BackgroundTasks,
    current_user=Depends(require_role("admin", "researcher")),
):
    job_id = str(uuid_module.uuid4())
    _jobs[job_id] = {
        "job_id": job_id, "model_name": request.model_name,
        "status": "queued", "progress_pct": 0.0,
        "current_epoch": None, "total_epochs": request.epochs,
        "best_auc": None, "elapsed_sec": None, "eta_sec": None,
        "error": None, "started_at": datetime.utcnow(),
        "completed_at": None, "model_path": None,
        "config": request.model_dump(),
    }
    background_tasks.add_task(_run_training_job, job_id, request)
    logger.info(f"Training job {job_id} queued for '{request.model_name}'")
    return {"job_id": job_id, "status": "queued", "model_name": request.model_name,
            "message": f"Training started. Poll /api/v1/models/jobs/{job_id} for progress."}

@router.get("/models/jobs", summary="List training jobs")
async def list_jobs(status: Optional[str] = None, limit: int = 20, current_user=Depends(get_current_user)):
    jobs = list(_jobs.values())
    if status:
        jobs = [j for j in jobs if j["status"] == status]
    jobs.sort(key=lambda j: j["started_at"], reverse=True)
    return {"jobs": jobs[:limit], "total": len(jobs)}

@router.get("/models/jobs/{job_id}", summary="Get training job status")
async def get_job(job_id: str, current_user=Depends(get_current_user)):
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    return _jobs[job_id]

@router.delete("/models/jobs/{job_id}", summary="Cancel training job")
async def cancel_job(job_id: str, current_user=Depends(require_role("admin", "researcher"))):
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    job = _jobs[job_id]
    if job["status"] in ("completed", "failed"):
        raise HTTPException(status_code=400, detail=f"Cannot cancel a {job['status']} job")
    job["status"] = "cancelled"
    return {"job_id": job_id, "status": "cancelled"}

async def _run_training_job(job_id: str, request: TrainingRequest):
    job = _jobs[job_id]
    job["status"] = "running"
    start = time.time()
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../../.."))
        from ml.python.models.trainer import MultiOmicsTrainer, TrainingConfig, MultiOmicsDataset
        from database.seeds.generate_synthetic_data import SyntheticDataGenerator
        import numpy as np, tempfile

        gen     = SyntheticDataGenerator(n_patients=request.n_patients, seed=42)
        patients = gen.generate_patients()
        omics    = gen.generate_omics_features(patients)
        n       = len(omics)
        clinical    = np.array([r["clinical"]    for r in omics], dtype=np.float32)
        genomic     = np.array([r["genomic"]     for r in omics], dtype=np.float32)
        proteomic   = np.array([r["proteomic"]   for r in omics], dtype=np.float32)
        metabolomic = np.array([r["metabolomic"] for r in omics], dtype=np.float32)
        targets     = np.array([[r["labels"][c] for c in ["ams","hape","hace","cvd","hypoxemia"]]
                                for r in omics], dtype=np.float32)
        idx     = np.random.default_rng(42).permutation(n)
        n_train = int(n * 0.70); n_val = int(n * 0.15)
        def sp(a, lo, hi): return a[idx[lo:hi]]
        train_ds = MultiOmicsDataset(sp(clinical,0,n_train),sp(genomic,0,n_train),sp(proteomic,0,n_train),sp(metabolomic,0,n_train),sp(targets,0,n_train))
        val_ds   = MultiOmicsDataset(sp(clinical,n_train,n_train+n_val),sp(genomic,n_train,n_train+n_val),sp(proteomic,n_train,n_train+n_val),sp(metabolomic,n_train,n_train+n_val),sp(targets,n_train,n_train+n_val))
        out_dir = os.path.join(tempfile.gettempdir(), "apex_models", job_id)
        tc = TrainingConfig(model_name=request.model_name, epochs=request.epochs, batch_size=request.batch_size,
                            learning_rate=request.learning_rate, dropout=request.dropout, patience=request.patience,
                            output_dir=out_dir, device="cpu", experiment_name=job_id)
        trainer = MultiOmicsTrainer(tc)
        orig    = trainer._train_epoch
        def patched(model, loader, criterion, optimizer, scheduler):
            result = orig(model, loader, criterion, optimizer, scheduler)
            ep = len(trainer.history["train_loss"])
            job["current_epoch"] = ep; job["progress_pct"] = round(ep/request.epochs*100,1)
            job["elapsed_sec"]   = round(time.time()-start,1)
            if trainer.history.get("val_auc_mean"):
                job["best_auc"] = round(max(trainer.history["val_auc_mean"]),4)
            if ep > 0: job["eta_sec"] = round(((time.time()-start)/ep)*(request.epochs-ep),1)
            return result
        trainer._train_epoch = patched
        results = await asyncio.get_event_loop().run_in_executor(None, trainer.train, train_ds, val_ds)
        job.update({"status":"completed","progress_pct":100.0,"completed_at":datetime.utcnow(),
                    "model_path":results["model_path"],"best_auc":round(results["best_val_auc"],4),
                    "elapsed_sec":round(time.time()-start,1),"eta_sec":0.0})
        logger.info(f"Job {job_id} completed. Best AUC={results['best_val_auc']:.4f}")
    except Exception as exc:
        logger.exception(f"Job {job_id} failed: {exc}")
        job.update({"status":"failed","error":str(exc),"completed_at":datetime.utcnow()})
