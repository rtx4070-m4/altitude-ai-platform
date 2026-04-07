"""APEX ML API — Predictions Router."""
from __future__ import annotations
import asyncio, uuid as uuid_module
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from loguru import logger
from pydantic import BaseModel, Field
from api.core.model_registry import ModelRegistry
from api.core.auth import get_current_user

router = APIRouter()

class VitalSignsInput(BaseModel):
    systolic_bp:      Optional[float] = Field(None, ge=50, le=300)
    diastolic_bp:     Optional[float] = Field(None, ge=20, le=200)
    heart_rate:       Optional[float] = Field(None, ge=20, le=300)
    spo2:             Optional[float] = Field(None, ge=50, le=100)
    respiratory_rate: Optional[float] = Field(None, ge=4, le=80)
    temperature:      Optional[float] = Field(None, ge=30, le=45)
    ams_score:        Optional[int]   = Field(None, ge=0, le=12)
    rmssd:            Optional[float] = Field(None, ge=0)

class ClinicalInput(BaseModel):
    age:            int   = Field(..., ge=0, le=120)
    gender:         str   = Field(..., pattern="^(male|female|non_binary|prefer_not_to_say)$")
    altitude_m:     float = Field(..., ge=0, le=9000)
    bmi:            Optional[float] = Field(None, ge=10, le=70)
    smoking:        Optional[str]   = Field(None)
    comorbidities:  List[str] = []
    medications:    List[str] = []

class GenomicInput(BaseModel):
    has_data:        bool = False
    snp_risk_score:  Optional[float] = None
    hba1c:           Optional[float] = None
    apoe_genotype:   Optional[str]   = None

class RiskPredictionRequest(BaseModel):
    patient_id:   Optional[UUID] = None
    vitals:       VitalSignsInput
    clinical:     ClinicalInput
    genomics:     Optional[GenomicInput] = None
    return_shap:  bool = False
    return_confidence_interval: bool = False

def _classify_risk(prob: float, condition: str) -> str:
    thresholds = {"ams":[0.20,0.40,0.65,0.80],"hape":[0.05,0.15,0.30,0.50],
                  "hace":[0.03,0.10,0.20,0.35],"cvd":[0.10,0.20,0.35,0.55],"hypoxemia":[0.15,0.30,0.50,0.70]}
    t = thresholds.get(condition, [0.20,0.40,0.60,0.80])
    if prob < t[0]: return "very_low"
    if prob < t[1]: return "low"
    if prob < t[2]: return "moderate"
    if prob < t[3]: return "high"
    return "very_high"

def _composite_score(probs: Dict, altitude_m: float) -> float:
    w = {"ams":0.25,"hape":0.30,"hace":0.20,"cvd":0.15,"hypoxemia":0.10}
    base = sum(probs.get(k,0)*v for k,v in w.items())
    return min(1.0, base * (1.0 + max(0,(altitude_m-3500)/10000)))

def _recommendations(risk_level: str, risks: list, clinical: ClinicalInput) -> List[str]:
    recs = []
    if risk_level in ("high","very_high"):
        recs += ["Immediate medical evaluation recommended.","Consider descent to lower altitude (>500m)."]
    for r in risks:
        if r["risk_level"] in ("high","very_high"):
            if r["condition"]=="HAPE": recs.append("HAPE: supplemental O2, nifedipine if available.")
            elif r["condition"]=="AMS": recs.append("AMS: rest, hydration, acetazolamide 250mg BID.")
            elif r["condition"]=="HACE": recs.append("HACE: immediate descent, dexamethasone 8mg.")
    if not recs: recs.append("Continue monitoring. Acclimatize gradually (300m/day above 3000m).")
    return recs[:5]

@router.post("/predict/risk", summary="Multi-condition health risk prediction")
async def predict_risk(
    request: RiskPredictionRequest,
    background_tasks: BackgroundTasks,
    current_user=Depends(get_current_user),
):
    import time, sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../.."))
    start_ms = time.perf_counter()*1000
    pred_id  = str(uuid_module.uuid4())
    try:
        predictor = await ModelRegistry.get_model("risk_predictor")
        from ml.python.preprocessing.feature_engineering import FeatureEngineer
        features = FeatureEngineer().transform(request)
        results  = await asyncio.get_event_loop().run_in_executor(
            None, predictor.predict, features, request.return_shap, request.return_confidence_interval)
        conditions = ["ams","hape","hace","cvd","hypoxemia"]
        risks = [{"condition": c.upper(), "probability": round(float(results["probabilities"][c]),4),
                  "risk_level": _classify_risk(results["probabilities"][c], c)} for c in conditions]
        composite = _composite_score(results["probabilities"], request.clinical.altitude_m)
        overall   = _classify_risk(composite, "ams")
        elapsed   = (time.perf_counter()*1000) - start_ms
        return {
            "prediction_id": pred_id,
            "patient_id":    str(request.patient_id) if request.patient_id else None,
            "predicted_at":  datetime.utcnow().isoformat(),
            "model_version": predictor.version,
            "processing_time_ms": round(elapsed, 2),
            "risks":         risks,
            "overall_risk_level": overall,
            "composite_score": round(composite, 4),
            "shap_explanations": [{"feature":k,"shap_value":round(v,5),"direction":"increases" if v>0 else "decreases"}
                                   for k,v in sorted((results.get("shap_values") or {}).items(), key=lambda x:-abs(x[1]))[:10]]
                                  if request.return_shap else None,
            "top_risk_factors": results.get("top_factors",[]),
            "recommendations":   _recommendations(overall, risks, request.clinical),
        }
    except Exception as exc:
        logger.exception(f"Prediction error: {exc}")
        raise HTTPException(status_code=500, detail=f"Prediction failed: {exc}")

@router.get("/predict/models", summary="List available models")
async def list_models(current_user=Depends(get_current_user)):
    models = await ModelRegistry.list_models()
    return {"models": models}
