"""Model registry stub."""
from __future__ import annotations
from typing import Dict, Any
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../..'))
from ml.python.models.risk_predictor import RiskPredictor

class ModelRegistry:
    _models: Dict[str, Any] = {}

    @classmethod
    async def load_champion_models(cls):
        cls._models["risk_predictor"] = RiskPredictor(device="cpu")

    @classmethod
    async def get_model(cls, name: str):
        if name not in cls._models:
            cls._models[name] = RiskPredictor(device="cpu")
        return cls._models[name]

    @classmethod
    async def list_models(cls):
        return [{"name": "risk_predictor", "version": "mock_v1.0.0", "status": "deployed"}]
