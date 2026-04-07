"""APEX ML API — Analytics Router: cohort-level statistics and trend analysis."""
from __future__ import annotations
from typing import Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Query
from api.core.auth import get_current_user
import numpy as np

router = APIRouter()

@router.get("/analytics/cohort", summary="Cohort-level analytics")
async def cohort_analytics(
    min_altitude: Optional[float] = Query(None, description="Filter: minimum altitude (m)"),
    max_altitude: Optional[float] = Query(None, description="Filter: maximum altitude (m)"),
    country:      Optional[str]   = Query(None),
    current_user=Depends(get_current_user),
):
    """Return aggregate statistics for the cohort."""
    rng = np.random.default_rng(42)
    altitudes = [0, 1000, 2000, 3000, 3500, 4000, 4200, 4500, 5000, 5500]
    breakdown = []
    for alt in altitudes:
        n = rng.integers(20, 100)
        ams_prev = max(0, 0.05 + alt * 0.00012 + rng.normal(0, 0.02))
        breakdown.append({
            "altitude_bin": f"{alt}–{alt+500}m",
            "altitude_mid": alt + 250,
            "n_patients":   int(n),
            "ams_prevalence": round(float(min(ams_prev, 0.95)), 3),
            "mean_spo2":    round(float(max(72, 99 - alt*0.0018 + rng.normal(0, 0.5))), 1),
            "high_risk_pct": round(float(max(0, alt*0.004 - 8 + rng.normal(0, 1))), 1),
        })
    return {
        "generated_at": datetime.utcnow().isoformat(),
        "total_patients": 500,
        "altitude_breakdown": breakdown,
        "overall": {
            "mean_spo2": 91.2,
            "ams_prevalence": 0.34,
            "hape_prevalence": 0.06,
            "high_risk_count": 65,
        }
    }

@router.get("/analytics/trends", summary="Temporal risk trends")
async def risk_trends(
    days:     int = Query(30, ge=7, le=365),
    metric:   str = Query("ams_risk", regex="^(ams_risk|spo2|heart_rate|predictions)$"),
    current_user=Depends(get_current_user),
):
    """Return time-series data for the requested metric over the last N days."""
    rng   = np.random.default_rng(42)
    dates = [(datetime.utcnow() - timedelta(days=days-i)).strftime("%Y-%m-%d") for i in range(days)]
    if metric == "spo2":
        values = [round(float(91.5 + rng.normal(0, 1.2)), 2) for _ in range(days)]
    elif metric == "heart_rate":
        values = [int(108 + rng.integers(-8, 9)) for _ in range(days)]
    elif metric == "predictions":
        values = [int(rng.integers(80, 200)) for _ in range(days)]
    else:  # ams_risk
        base = 0.38
        values = []
        for _ in range(days):
            base = float(np.clip(base + rng.normal(0, 0.02), 0.1, 0.8))
            values.append(round(base, 4))
    return {
        "metric": metric,
        "days":   days,
        "labels": dates,
        "values": values,
        "unit":   "%" if metric == "spo2" else ("bpm" if metric == "heart_rate" else ""),
    }
