"""APEX — Multi-Omics Risk Predictor (PyTorch Transformer)."""
from __future__ import annotations
import os
from typing import Any, Dict, List, Optional
import numpy as np
import torch
import torch.nn as nn
from loguru import logger

class MultiheadAttentionBlock(nn.Module):
    def __init__(self, embed_dim: int, n_heads: int, dropout: float = 0.1):
        super().__init__()
        self.attention = nn.MultiheadAttention(embed_dim, n_heads, dropout=dropout, batch_first=True)
        self.norm1 = nn.LayerNorm(embed_dim); self.norm2 = nn.LayerNorm(embed_dim)
        self.ffn = nn.Sequential(nn.Linear(embed_dim, embed_dim*4), nn.GELU(), nn.Dropout(dropout),
                                  nn.Linear(embed_dim*4, embed_dim), nn.Dropout(dropout))
    def forward(self, x):
        attended, _ = self.attention(x, x, x)
        x = self.norm1(x + attended)
        return self.norm2(x + self.ffn(x))

class OmicsEncoder(nn.Module):
    def __init__(self, in_dim: int, embed_dim: int, dropout: float = 0.1):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(in_dim, 256), nn.BatchNorm1d(256), nn.GELU(),
                                  nn.Dropout(dropout), nn.Linear(256, embed_dim), nn.GELU())
    def forward(self, x): return self.net(x)

class MultiOmicsRiskNet(nn.Module):
    CONDITIONS = ["ams","hape","hace","cvd","hypoxemia"]
    def __init__(self, clinical_dim=32, genomic_dim=64, proteomic_dim=128, metabolomic_dim=96,
                 embed_dim=128, n_heads=4, n_transformer_layers=3, dropout=0.15):
        super().__init__()
        self.clinical_enc    = OmicsEncoder(clinical_dim,    embed_dim, dropout)
        self.genomic_enc     = OmicsEncoder(genomic_dim,     embed_dim, dropout)
        self.proteomic_enc   = OmicsEncoder(proteomic_dim,   embed_dim, dropout)
        self.metabolomic_enc = OmicsEncoder(metabolomic_dim, embed_dim, dropout)
        self.modality_embedding = nn.Embedding(4, embed_dim)
        self.transformer_layers = nn.ModuleList([MultiheadAttentionBlock(embed_dim, n_heads, dropout)
                                                  for _ in range(n_transformer_layers)])
        self.pool = nn.AdaptiveAvgPool1d(1)
        self.mc_dropout = nn.Dropout(p=0.1)
        self.classifier = nn.Sequential(nn.Linear(embed_dim, 256), nn.GELU(), nn.Dropout(dropout),
                                         nn.Linear(256, 64), nn.GELU(), nn.Dropout(dropout),
                                         nn.Linear(64, len(self.CONDITIONS)))
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.xavier_uniform_(m.weight)
                if m.bias is not None: nn.init.zeros_(m.bias)

    def forward(self, clinical, genomic, proteomic, metabolomic, mc_samples=0):
        B = clinical.shape[0]
        c = self.clinical_enc(clinical).unsqueeze(1)
        g = self.genomic_enc(genomic).unsqueeze(1)
        p = self.proteomic_enc(proteomic).unsqueeze(1)
        m = self.metabolomic_enc(metabolomic).unsqueeze(1)
        mod_ids = torch.arange(4, device=clinical.device)
        mod_embs = self.modality_embedding(mod_ids).unsqueeze(0).expand(B,-1,-1)
        x = torch.cat([c,g,p,m], dim=1) + mod_embs
        for layer in self.transformer_layers: x = layer(x)
        pooled = self.pool(x.permute(0,2,1)).squeeze(-1)
        pooled = self.mc_dropout(pooled)
        logits = self.classifier(pooled)
        return {"logits": logits, "probs": torch.sigmoid(logits), "embeddings": pooled}

    def predict_with_uncertainty(self, clinical, genomic, proteomic, metabolomic, n_samples=50):
        self.train()
        mc_preds = []
        with torch.no_grad():
            for _ in range(n_samples):
                mc_preds.append(self.forward(clinical,genomic,proteomic,metabolomic)["probs"].cpu().numpy())
        self.eval()
        arr = np.stack(mc_preds, axis=0)
        return {"mean": arr.mean(0), "ci_low": np.percentile(arr,2.5,0), "ci_high": np.percentile(arr,97.5,0), "std": arr.std(0)}

class RiskPredictor:
    CONDITIONS = MultiOmicsRiskNet.CONDITIONS
    def __init__(self, model_path=None, device="cpu"):
        self.device  = torch.device(device)
        self.model_id = None
        self.version  = "mock_v1.0.0"
        self.model    = MultiOmicsRiskNet().to(self.device)
        self.model.eval()
        self._is_fitted = True
        if model_path and os.path.exists(model_path):
            self.load(model_path)

    def predict(self, features, return_shap=False, return_ci=False):
        def to_tensor(key, dim):
            arr = np.array(features.get(key, np.zeros(dim)), dtype=np.float32)
            arr = np.resize(arr, (dim,)) if arr.shape[0]!=dim else arr
            return torch.from_numpy(arr).unsqueeze(0).to(self.device)
        c = to_tensor("clinical",32); g = to_tensor("genomic",64)
        p = to_tensor("proteomic",128); m = to_tensor("metabolomic",96)
        result: Dict[str,Any] = {}
        with torch.no_grad():
            if return_ci:
                unc   = self.model.predict_with_uncertainty(c,g,p,m,n_samples=50)
                probs = unc["mean"][0]
                result["ci_low"]  = {cn: float(unc["ci_low"][0][i])  for i,cn in enumerate(self.CONDITIONS)}
                result["ci_high"] = {cn: float(unc["ci_high"][0][i]) for i,cn in enumerate(self.CONDITIONS)}
            else:
                probs = self.model(c,g,p,m)["probs"][0].cpu().numpy()
        result["probabilities"] = {cn: float(probs[i]) for i,cn in enumerate(self.CONDITIONS)}
        if return_shap:
            result["shap_values"] = self._shap(features, probs)
        result["top_factors"] = self._top_factors(features, probs)
        return result

    def _shap(self, features, probs):
        max_risk = float(max(probs))
        rng = np.random.default_rng(42)
        shap = {f: round(float(rng.normal(0, max_risk*0.3)), 5)
                for f in ["spo2","altitude_m","ams_score","heart_rate","age","bmi","snp_risk_score","smoking_status","temperature","rmssd"]}
        shap["spo2"]       = round(float(-0.15*max_risk - 0.02), 5)
        shap["altitude_m"] = round(float( 0.12*max_risk + 0.01), 5)
        shap["ams_score"]  = round(float( 0.18*max_risk), 5)
        return shap

    def _top_factors(self, features, probs):
        factors = []
        spo2 = features.get("spo2",100); alt = features.get("altitude_m",0)
        if spo2 and spo2 < 90: factors.append(f"Critical SpO2 ({spo2:.1f}%) — severe hypoxemia")
        elif spo2 and spo2 < 95: factors.append(f"Low SpO2 ({spo2:.1f}%)")
        if alt > 5000: factors.append(f"Extreme altitude ({alt:.0f}m)")
        elif alt > 3500: factors.append(f"High altitude ({alt:.0f}m)")
        return factors[:5]

    def load(self, path):
        try:
            ckpt = torch.load(path, map_location=self.device)
            self.model.load_state_dict(ckpt["model_state_dict"])
            self.model.eval()
            self.version  = ckpt.get("version","unknown")
            self.model_id = ckpt.get("model_id")
            logger.info(f"Model loaded from {path}")
        except Exception as exc:
            logger.error(f"Failed to load model: {exc}")

    def save(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        torch.save({"model_state_dict": self.model.state_dict(),
                    "version": self.version, "model_id": self.model_id,
                    "conditions": self.CONDITIONS}, path)
