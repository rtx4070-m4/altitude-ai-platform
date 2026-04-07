"""APEX ML API — simulation Router."""
from fastapi import APIRouter
router = APIRouter()

@router.get("/simulation/status")
async def simulation_status():
    return {"status": "ok", "module": "simulation"}
