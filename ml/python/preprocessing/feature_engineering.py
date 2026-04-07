"""
APEX — Feature Engineering Pipeline
Transforms raw clinical/vitals requests into model-ready feature vectors.
"""

from __future__ import annotations
from typing import Any, Dict, Optional
import numpy as np


class FeatureEngineer:
    """
    Transforms a RiskPredictionRequest into multi-modal feature vectors.

    Output keys: clinical (32), genomic (64), proteomic (128), metabolomic (96)
    plus raw scalar features for SHAP labelling.
    """

    CLINICAL_DIM    = 32
    GENOMIC_DIM     = 64
    PROTEOMIC_DIM   = 128
    METABOLOMIC_DIM = 96

    # Normalization ranges (min, max)
    _RANGES: Dict[str, tuple] = {
        "age":            (0,    120),
        "altitude_m":     (0,   9000),
        "bmi":            (10,    70),
        "spo2":           (60,   100),
        "heart_rate":     (20,   300),
        "systolic_bp":    (50,   300),
        "diastolic_bp":   (20,   200),
        "temperature":    (30,    45),
        "ams_score":      (0,     12),
        "respiratory_rate":(4,    80),
        "rmssd":          (0,    200),
        "snp_risk_score": (-5,     5),
        "hba1c":          (3,     20),
    }

    def transform(self, request) -> Dict[str, Any]:
        """
        Convert a prediction request into numpy feature arrays.
        Missing values are imputed with population medians.
        """
        vitals  = request.vitals
        clin    = request.clinical
        genomics = getattr(request, "genomics", None)

        # ── Clinical features (32-dim) ───────────────────────────
        clinical_raw = {
            "altitude_m":       getattr(clin, "altitude_m", 0),
            "age":              getattr(clin, "age", 35),
            "gender_male":      1.0 if getattr(clin, "gender", "") == "male" else 0.0,
            "bmi":              getattr(clin, "bmi", 23.0) or 23.0,
            "smoking_current":  1.0 if getattr(clin, "smoking", "") == "current" else 0.0,
            "smoking_former":   1.0 if getattr(clin, "smoking", "") == "former" else 0.0,
            "spo2":             getattr(vitals, "spo2", 95.0) or 95.0,
            "heart_rate":       getattr(vitals, "heart_rate", 70) or 70,
            "systolic_bp":      getattr(vitals, "systolic_bp", 120) or 120,
            "diastolic_bp":     getattr(vitals, "diastolic_bp", 80) or 80,
            "temperature":      getattr(vitals, "temperature", 36.8) or 36.8,
            "ams_score":        getattr(vitals, "ams_score", 0) or 0,
            "respiratory_rate": getattr(vitals, "respiratory_rate", 14) or 14,
            "rmssd":            getattr(vitals, "rmssd", 35) or 35,
            "n_comorbidities":  len(getattr(clin, "comorbidities", []) or []),
            "n_medications":    len(getattr(clin, "medications", []) or []),
        }

        # Altitude derived features
        alt = clinical_raw["altitude_m"]
        clinical_raw["alt_above_3500"] = max(0.0, alt - 3500) / 5500
        clinical_raw["alt_above_4500"] = max(0.0, alt - 4500) / 4500
        clinical_raw["hypoxia_index"]  = max(0.0, 95.0 - clinical_raw["spo2"]) / 30.0

        # Normalise
        clinical_vec = self._normalise_dict(clinical_raw)

        # Pad/trim to CLINICAL_DIM
        clinical_arr = np.array(clinical_vec, dtype=np.float32)
        clinical_arr = self._pad_or_trim(clinical_arr, self.CLINICAL_DIM)

        # ── Genomic features (64-dim) ────────────────────────────
        genomic_arr = np.zeros(self.GENOMIC_DIM, dtype=np.float32)
        if genomics is not None:
            genomic_arr[0] = self._norm(getattr(genomics, "snp_risk_score", 0) or 0, -5, 5)
            genomic_arr[1] = self._norm(getattr(genomics, "hba1c", 5.5) or 5.5, 3, 20)
            genomic_arr[2] = float(getattr(genomics, "has_data", False))
        # Remaining dims = zero (no data) — model handles missing modality

        # ── Proteomic features (128-dim) ─────────────────────────
        # In production: actual plasma protein measurements from lab panel
        # Here: derive from altitude + clinical proxies
        proteomic_arr = np.zeros(self.PROTEOMIC_DIM, dtype=np.float32)
        # EPO-like signal (increases with altitude)
        proteomic_arr[0] = clinical_raw["alt_above_3500"]
        # HIF-1α surrogate (correlated with hypoxia)
        proteomic_arr[1] = clinical_raw["hypoxia_index"]
        # Inflammatory markers (correlated with AMS score)
        ams_norm = clinical_raw["ams_score"] / 12.0
        proteomic_arr[5]  = ams_norm
        proteomic_arr[6]  = ams_norm * 0.8 + np.random.normal(0, 0.05)
        # Add mild noise for remaining dims to avoid all-zeros degeneracy
        rng = np.random.default_rng(int(alt) % 10000)
        proteomic_arr[10:] = rng.normal(0, 0.1, self.PROTEOMIC_DIM - 10).astype(np.float32)

        # ── Metabolomic features (96-dim) ────────────────────────
        # 2,3-DPG (oxygen affinity), lactate, and other altitude-responsive metabolites
        metabolomic_arr = np.zeros(self.METABOLOMIC_DIM, dtype=np.float32)
        metabolomic_arr[3]  = clinical_raw["alt_above_3500"]    # 2,3-DPG proxy
        metabolomic_arr[10] = -clinical_raw["hypoxia_index"]    # Lactate (inverse SpO2)
        metabolomic_arr[15:] = rng.normal(0, 0.1, self.METABOLOMIC_DIM - 15).astype(np.float32)

        return {
            "clinical":    clinical_arr,
            "genomic":     genomic_arr,
            "proteomic":   proteomic_arr,
            "metabolomic": metabolomic_arr,
            # Also return raw scalars for SHAP labelling
            **clinical_raw,
        }

    def _normalise_dict(self, d: Dict[str, float]) -> list:
        result = []
        for key, val in d.items():
            if key in self._RANGES:
                lo, hi = self._RANGES[key]
                result.append(self._norm(float(val), lo, hi))
            else:
                # Binary or already normalised
                result.append(float(val))
        return result

    @staticmethod
    def _norm(val: float, lo: float, hi: float) -> float:
        """Min-max normalise to [0, 1]."""
        if hi == lo:
            return 0.0
        return float(np.clip((val - lo) / (hi - lo), 0.0, 1.0))

    @staticmethod
    def _pad_or_trim(arr: np.ndarray, target_len: int) -> np.ndarray:
        if len(arr) >= target_len:
            return arr[:target_len]
        return np.pad(arr, (0, target_len - len(arr)), mode="constant")
