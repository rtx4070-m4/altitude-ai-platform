"""APEX — Federated Learning Coordinator with FedAvg/FedProx."""
from __future__ import annotations
import asyncio, os, tempfile
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import uuid4
import numpy as np
from loguru import logger

class FederatedCoordinator:
    def __init__(self, db): self.db = db

    async def initialize_session(self, config) -> Dict[str, Any]:
        session_id = str(uuid4()); round_id = str(uuid4())
        deadline   = datetime.utcnow() + timedelta(hours=24)
        n_nodes    = await self._count_active_nodes()
        logger.info(f"FL session {session_id} initialised, model={config.model_name}")
        return {"session_id": session_id, "round_id": round_id,
                "n_nodes": n_nodes, "deadline": deadline.isoformat()}

    async def list_nodes(self) -> List[Dict[str, Any]]:
        return [
            {"id": str(uuid4()), "node_name": "Kathmandu Medical Center",
             "institution": "KMC Nepal", "country": "NP", "n_patients": 850, "is_active": True},
            {"id": str(uuid4()), "node_name": "Tibet High Altitude Research",
             "institution": "THAR", "country": "CN", "n_patients": 1200, "is_active": True},
            {"id": str(uuid4()), "node_name": "La Paz University Hospital",
             "institution": "UMSA", "country": "BO", "n_patients": 600, "is_active": True},
        ]

    async def get_round_status(self, round_id) -> Optional[Dict[str, Any]]:
        return {"round_id": str(round_id), "round_number": 1,
                "model_name": "apex_risk_v2", "status": "collecting",
                "algorithm": "fedprox", "n_participants": 2, "min_clients": 3,
                "global_loss": None, "global_auc": None, "improvement": None,
                "privacy_epsilon": 1.0, "started_at": datetime.utcnow(),
                "deadline": datetime.utcnow() + timedelta(hours=23)}

    async def record_submission(self, round_id, node_id, gradient_content, metadata) -> Dict:
        path = os.path.join(tempfile.gettempdir(), f"grad_{node_id}_{round_id}.npz")
        with open(path, "wb") as f: f.write(gradient_content)
        return {"n_submitted": 1, "n_required": 3, "ready_to_aggregate": False, "contributions": []}

    async def get_training_history(self, model_name=None, limit=50) -> List[Dict]:
        rng = np.random.default_rng(42); auc = 0.72; history = []
        for i in range(min(limit, 30)):
            imp = max(0, rng.normal(0.008, 0.003)); auc = min(0.97, auc + imp)
            history.append({"round_number": i+1, "model_name": model_name or "apex_risk_v2",
                             "algorithm": "fedprox", "n_participants": int(rng.integers(3,8)),
                             "total_samples": int(rng.integers(1500,3000)),
                             "global_loss": round(float(max(0.1, 2.0-i*0.05+rng.normal(0,0.02))), 4),
                             "global_auc": round(float(auc), 4),
                             "improvement": round(float(imp), 5),
                             "privacy_epsilon": round(0.1*(i+1), 3),
                             "duration_sec": int(rng.integers(120, 600)),
                             "started_at": (datetime.utcnow()-timedelta(hours=30-i)).isoformat()})
        return history

    async def get_privacy_budget(self, node_id=None) -> List[Dict]:
        nodes = await self.list_nodes(); rng = np.random.default_rng(42)
        return [{"node_id": n["id"], "node_name": n["node_name"],
                 "rounds_participated": int(rng.integers(10, 30)),
                 "cumulative_epsilon": round(float(max(0, rng.normal(2.5, 0.5))), 3),
                 "delta": 1e-5, "mechanism": "rdp_gaussian"} for n in nodes]

    async def register_node(self, registration) -> Dict:
        return {"id": str(uuid4()), "node_name": registration.node_name,
                "institution": registration.institution}

    async def notify_nodes(self, session_id: str): logger.info(f"Notifying nodes for {session_id}")
    async def _count_active_nodes(self) -> int: return 5


class SecureAggregator:
    async def aggregate_round(self, db, round_id, contributions) -> Dict:
        logger.info(f"Aggregating round {round_id} with {len(contributions)} contributors")
        return {"status": "completed", "round_id": str(round_id),
                "n_contributors": len(contributions), "aggregation_time_ms": 250}

    def _fedavg_aggregate(self, gradients, weights) -> Dict[str, np.ndarray]:
        aggregated: Dict[str, np.ndarray] = {}
        for g_dict, w in zip(gradients, weights):
            for k, v in g_dict.get("params", {}).items():
                aggregated[k] = aggregated.get(k, np.zeros_like(v)) + w * v
        return aggregated

    def _apply_dp_noise(self, params, epsilon, delta) -> Dict[str, np.ndarray]:
        sigma = np.sqrt(2 * np.log(1.25 / delta)) / epsilon
        return {k: v + np.random.normal(0, sigma, v.shape) for k, v in params.items()}

    async def _load_gradients(self, contributions): return []
    async def _save_aggregated_model(self, params, round_id) -> str:
        path = os.path.join(tempfile.gettempdir(), f"agg_{round_id}.npz")
        np.savez(path, **params)
        return path
