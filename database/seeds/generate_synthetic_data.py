"""
APEX — Synthetic Dataset Generator
Generates realistic synthetic clinical, genomic, and omics data
for demo/testing purposes using statistical models.
"""

from __future__ import annotations

import csv
import json
import os
import random
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
from faker import Faker
from loguru import logger
from rich.console import Console
from rich.progress import track

fake = Faker()
console = Console()
rng = np.random.default_rng(42)
OUTPUT_DIR = Path(__file__).parent / "generated"


# ─── High-altitude Health Statistical Models ─────────────────────

def ams_probability(altitude_m: float, age: int, smoking: bool, prior_ams: bool) -> float:
    """Logistic model for AMS probability."""
    logit = -4.0
    logit += 0.0008 * max(0, altitude_m - 2500)
    logit += 0.015 * max(0, age - 40)
    logit += 0.8 if smoking else 0
    logit += 1.2 if prior_ams else 0
    logit += rng.normal(0, 0.3)
    return float(1 / (1 + np.exp(-logit)))


def spo2_expected(altitude_m: float, age: int) -> float:
    """Expected SpO2 at altitude (regression model)."""
    base = 99.0
    base -= 0.0018 * altitude_m
    base -= 0.03 * max(0, age - 30)
    base += rng.normal(0, 1.5)
    return float(np.clip(base, 60, 100))


def heart_rate_expected(altitude_m: float, exertion: float = 0.5) -> float:
    """Expected resting HR with altitude adaptation."""
    base = 65 + altitude_m * 0.003 + exertion * 20
    return float(np.clip(base + rng.normal(0, 8), 40, 180))


# ─── Patient Generator ────────────────────────────────────────────

class SyntheticDataGenerator:

    ALTITUDES = [0, 500, 1000, 1500, 2500, 3200, 3800, 4200, 4500, 5000, 5500]
    ICD10_CODES = [
        ("T70.2", "Other and unspecified effects of high altitude"),
        ("J81.0", "Acute pulmonary edema"),
        ("G93.4", "Other and unspecified encephalopathy"),
        ("I10",   "Essential (primary) hypertension"),
        ("E11.9", "Type 2 diabetes mellitus without complications"),
        ("J45.20","Mild intermittent asthma, uncomplicated"),
        ("R09.02","Hypoxemia"),
    ]
    MEDICATIONS = [
        "Acetazolamide", "Nifedipine", "Dexamethasone", "Ibuprofen",
        "Aspirin", "Metoprolol", "Lisinopril", "Atorvastatin",
        "Sildenafil", "Furosemide",
    ]
    ETHNICITIES = ["South Asian", "East Asian", "Tibetan", "Andean", "European", "African", "Middle Eastern"]

    def __init__(self, n_patients: int = 500, seed: int = 42):
        self.n_patients = n_patients
        rng = np.random.default_rng(seed)
        self.rng = rng
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    def generate_all(self) -> Dict[str, Path]:
        """Generate all synthetic datasets."""
        console.print("[bold green]APEX Synthetic Data Generator[/bold green]")

        patients  = self.generate_patients()
        vitals    = self.generate_vitals(patients)
        labs      = self.generate_labs(patients)
        diagnoses = self.generate_diagnoses(patients)
        meds      = self.generate_medications(patients)
        omics     = self.generate_omics_features(patients)

        # Save CSV files
        paths = {}
        paths["patients"]  = self._save_csv("patients.csv", patients)
        paths["vitals"]    = self._save_csv("vitals.csv", vitals)
        paths["labs"]      = self._save_csv("labs.csv", labs)
        paths["diagnoses"] = self._save_csv("diagnoses.csv", diagnoses)
        paths["meds"]      = self._save_csv("medications.csv", meds)
        paths["omics"]     = self._save_json("omics_features.json", omics)

        console.print(f"[green]✓ Generated {len(patients)} patients[/green]")
        console.print(f"[green]✓ Generated {len(vitals)} vital sign records[/green]")
        console.print(f"[green]✓ Generated {len(labs)} lab results[/green]")
        console.print(f"[green]✓ Files saved to: {OUTPUT_DIR}[/green]")

        return paths

    def generate_patients(self) -> List[Dict]:
        patients = []
        for i in track(range(self.n_patients), description="Generating patients..."):
            age         = int(self.rng.integers(18, 80))
            altitude    = float(self.rng.choice(self.ALTITUDES))
            gender      = self.rng.choice(["male", "female"], p=[0.52, 0.48])
            smoking     = self.rng.random() < (0.25 if gender == "male" else 0.15)
            bmi         = float(self.rng.normal(24, 4))
            ethnicity   = self.rng.choice(self.ETHNICITIES)

            # Altitude-adapted physiology (Tibetan/Andean populations)
            if ethnicity in ["Tibetan", "Andean"]:
                altitude_adjusted = True
            else:
                altitude_adjusted = False

            patients.append({
                "id":               str(uuid.uuid4()),
                "study_id":         f"APX-{1000 + i:04d}",
                "date_of_birth":    (date.today() - timedelta(days=age * 365)).isoformat(),
                "gender":           gender,
                "ethnicity":        ethnicity,
                "altitude_m":       altitude,
                "latitude":         float(self.rng.uniform(27, 42)),   # Himalayan region
                "longitude":        float(self.rng.uniform(80, 105)),
                "country":          self.rng.choice(["NP", "CN", "IN", "BO", "PE", "PK"]),
                "height_cm":        float(self.rng.normal(165, 10)),
                "weight_kg":        float(np.clip(bmi * (1.65 ** 2), 40, 150)),
                "smoking_status":   "current" if smoking else self.rng.choice(["never", "former"], p=[0.7, 0.3]),
                "altitude_adapted": altitude_adjusted,
                "created_at":       (datetime.utcnow() - timedelta(days=int(self.rng.integers(1, 730)))).isoformat(),
            })
        return patients

    def generate_vitals(self, patients: List[Dict]) -> List[Dict]:
        vitals = []
        for patient in track(patients, description="Generating vitals..."):
            altitude  = patient["altitude_m"]
            age       = (date.today() - date.fromisoformat(patient["date_of_birth"])).days // 365
            adapted   = patient["altitude_adapted"]

            n_records = int(self.rng.integers(5, 30))
            for j in range(n_records):
                spo2   = spo2_expected(altitude, age)
                if adapted:
                    spo2 = min(100, spo2 + 2.0)  # Adapted populations have better SpO2

                hr     = heart_rate_expected(altitude, exertion=self.rng.random() * 0.5)
                sys_bp = float(np.clip(self.rng.normal(120, 15) + altitude * 0.002, 80, 200))
                dia_bp = float(np.clip(self.rng.normal(78, 10),  50, 130))
                temp   = float(self.rng.normal(36.8, 0.4))
                rr     = float(np.clip(12 + altitude * 0.001 + self.rng.normal(0, 2), 8, 40))
                ams    = self._sample_ams_score(ams_probability(altitude, age, patient["smoking_status"] == "current", False))

                record_time = datetime.utcnow() - timedelta(days=int(self.rng.integers(0, 365)), hours=int(self.rng.integers(0, 24)))

                vitals.append({
                    "id":               str(uuid.uuid4()),
                    "patient_id":       patient["id"],
                    "recorded_at":      record_time.isoformat(),
                    "source":           self.rng.choice(["manual", "wearable", "iot"], p=[0.4, 0.4, 0.2]),
                    "systolic_bp":      round(sys_bp, 1),
                    "diastolic_bp":     round(dia_bp, 1),
                    "heart_rate":       int(hr),
                    "spo2":             round(spo2, 1),
                    "respiratory_rate": int(rr),
                    "temperature":      round(temp, 1),
                    "ams_score":        ams,
                    "rmssd":            round(float(self.rng.exponential(35)), 2),
                })
        return vitals

    def _sample_ams_score(self, prob: float) -> int:
        if self.rng.random() > prob:
            return int(self.rng.integers(0, 2))
        else:
            return int(self.rng.integers(3, 13))

    def generate_labs(self, patients: List[Dict]) -> List[Dict]:
        labs = []
        lab_panels = {
            "CBC": [
                ("hemoglobin", 14.0, 18.0, 12.0, 18.0, "g/dL", None),
                ("hematocrit", 42.0,  52.0, 36.0, 52.0, "%", None),
                ("rbc",         4.5,   5.5,  3.8,  5.8, "10^6/uL", None),
                ("wbc",         7.0,  10.0,  4.0, 11.0, "10^3/uL", None),
                ("platelets", 250.0, 280.0, 150.0, 400.0, "10^3/uL", None),
            ],
            "Metabolic": [
                ("glucose",      95.0,  10.0,  70.0, 99.0, "mg_dl", "2345-7"),
                ("creatinine",    1.0,   0.2,   0.6,  1.2, "mg_dl", "2160-0"),
                ("sodium",      140.0,   3.0, 136.0, 145.0, "mmol_l", "2951-2"),
                ("potassium",     4.2,   0.5,   3.5,  5.1, "mmol_l", "2823-3"),
                ("bicarbonate",  24.0,   4.0,  22.0, 29.0, "mmol_l", "1963-8"),
            ],
            "Endocrine": [
                ("tsh",          2.5,   1.5,  0.4,   4.0, "meu_ml", "3016-3"),
                ("cortisol",    18.0,   8.0,  6.0,  28.0, "ug_dl", "2141-0"),
                ("epo_level",   15.0,  10.0,  4.3,  29.0, "meu_ml", "2335-8"),
            ],
        }
        for patient in patients:
            altitude = patient["altitude_m"]
            n_panels = int(self.rng.integers(1, 4))
            panels   = self.rng.choice(list(lab_panels.keys()), n_panels, replace=False)

            for panel in panels:
                for test_data in lab_panels[panel]:
                    name, mean, std, ref_low, ref_high, unit, loinc = test_data

                    # Altitude adjustment
                    val = float(self.rng.normal(mean, std))
                    if "hemoglobin" in name or "hematocrit" in name or "rbc" in name:
                        val += altitude * 0.00035  # High-altitude polycythemia
                    if "epo_level" in name:
                        val += altitude * 0.003

                    result_date = datetime.utcnow() - timedelta(days=int(self.rng.integers(0, 180)))
                    labs.append({
                        "id":           str(uuid.uuid4()),
                        "patient_id":   patient["id"],
                        "panel_name":   panel,
                        "test_name":    name,
                        "result_value": round(val, 2),
                        "unit":         unit,
                        "reference_low":  ref_low,
                        "reference_high": ref_high,
                        "loinc_code":   loinc,
                        "resulted_at":  result_date.isoformat(),
                    })
        return labs

    def generate_diagnoses(self, patients: List[Dict]) -> List[Dict]:
        diagnoses = []
        for patient in patients:
            altitude = patient["altitude_m"]
            n_diags  = int(self.rng.integers(0, 4))

            # Weight toward altitude-related conditions at high altitudes
            weights = np.ones(len(self.ICD10_CODES))
            if altitude > 3500:
                weights[0] *= 4.0   # AMS
                weights[1] *= 2.5   # HAPE
                weights[6] *= 3.0   # Hypoxemia
            weights /= weights.sum()

            chosen = self.rng.choice(len(self.ICD10_CODES), n_diags, p=weights, replace=False)
            for idx in chosen:
                code, desc = self.ICD10_CODES[idx]
                diag_date = date.today() - timedelta(days=int(self.rng.integers(0, 365)))
                diagnoses.append({
                    "id":             str(uuid.uuid4()),
                    "patient_id":     patient["id"],
                    "icd10_code":     code,
                    "icd10_desc":     desc,
                    "diagnosis_type": "principal",
                    "diagnosed_at":   diag_date.isoformat(),
                    "confidence":     round(float(self.rng.uniform(0.6, 0.99)), 3),
                })
        return diagnoses

    def generate_medications(self, patients: List[Dict]) -> List[Dict]:
        meds_records = []
        for patient in patients:
            altitude = patient["altitude_m"]
            n_meds   = int(self.rng.integers(0, 4))
            chosen   = self.rng.choice(self.MEDICATIONS, n_meds, replace=False)

            if altitude > 3800 and self.rng.random() < 0.4:
                chosen = list(chosen) + ["Acetazolamide"]  # Common prophylaxis

            for med in chosen:
                start_date = date.today() - timedelta(days=int(self.rng.integers(0, 180)))
                meds_records.append({
                    "id":           str(uuid.uuid4()),
                    "patient_id":   patient["id"],
                    "generic_name": med,
                    "dose_value":   float(self.rng.choice([125, 250, 500, 10, 20, 40, 80])),
                    "dose_unit":    "mg",
                    "frequency":    self.rng.choice(["QD", "BID", "TID", "PRN"]),
                    "route":        "oral",
                    "start_date":   start_date.isoformat(),
                })
        return meds_records

    def generate_omics_features(self, patients: List[Dict]) -> List[Dict]:
        """Generate synthetic multi-omics feature vectors for ML training."""
        records = []
        for patient in patients:
            altitude = patient["altitude_m"]
            age      = (date.today() - date.fromisoformat(patient["date_of_birth"])).days // 365
            adapted  = patient["altitude_adapted"]

            # Clinical features (32-dim)
            clinical = np.array([
                altitude / 9000,
                age / 100,
                1.0 if patient["gender"] == "male" else 0.0,
                1.0 if adapted else 0.0,
                float(patient["weight_kg"]) / 150.0,
                spo2_expected(altitude, age) / 100,
                heart_rate_expected(altitude) / 200,
                ams_probability(altitude, age, False, False),
                *self.rng.normal(0, 1, 24),  # Other clinical covariates
            ], dtype=np.float32)

            # Genomic features (64-dim PRS scores)
            genomic = np.array([
                float(self.rng.normal(0, 1)),   # AMS PRS
                float(self.rng.normal(0, 1)),   # HAPE PRS
                float(self.rng.normal(0, 1)),   # CVD PRS
                1.0 if adapted else 0.0,         # EPAS1 variant (altitude adaptation)
                float(self.rng.normal(0, 1)),   # PPARA variant
                *self.rng.normal(0, 0.5, 59),   # Other SNP scores
            ], dtype=np.float32)

            # Proteomic (128-dim plasma proteins)
            base_protein = self.rng.normal(0, 1, 128)
            if altitude > 3500:
                base_protein[0] += 1.5   # EPO upregulated at high altitude
                base_protein[1] += 0.8   # HIF-1α markers
                base_protein[5] -= 0.6   # Anti-inflammatory proteins
            proteomic = base_protein.astype(np.float32)

            # Metabolomic (96-dim metabolite concentrations)
            base_meta = self.rng.normal(0, 1, 96)
            if altitude > 3500:
                base_meta[3]  += 0.9   # 2,3-DPG (oxygen binding adaptation)
                base_meta[10] -= 0.5   # Lactate change at altitude
            metabolomic = base_meta.astype(np.float32)

            # Labels (multi-label)
            ams_prob  = ams_probability(altitude, age, patient["smoking_status"] == "current", False)
            hape_prob = float(np.clip(ams_prob * 0.3 + self.rng.normal(0, 0.05), 0, 1))
            hace_prob = float(np.clip(ams_prob * 0.15 + self.rng.normal(0, 0.03), 0, 1))
            cvd_prob  = float(np.clip(0.05 * age / 50 + self.rng.normal(0, 0.03), 0, 1))
            hyp_prob  = float(np.clip(1 - spo2_expected(altitude, age) / 100 + self.rng.normal(0, 0.05), 0, 1))

            labels = {
                "ams":       int(self.rng.random() < ams_prob),
                "hape":      int(self.rng.random() < hape_prob),
                "hace":      int(self.rng.random() < hace_prob),
                "cvd":       int(self.rng.random() < cvd_prob),
                "hypoxemia": int(self.rng.random() < hyp_prob),
            }

            records.append({
                "patient_id":   patient["id"],
                "clinical":     clinical.tolist(),
                "genomic":      genomic.tolist(),
                "proteomic":    proteomic.tolist(),
                "metabolomic":  metabolomic.tolist(),
                "labels":       labels,
                "altitude_m":   altitude,
            })
        return records

    def _save_csv(self, filename: str, records: List[Dict]) -> Path:
        path = OUTPUT_DIR / filename
        if not records:
            return path
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=records[0].keys())
            writer.writeheader()
            writer.writerows(records)
        logger.info(f"Saved {len(records)} records → {path}")
        return path

    def _save_json(self, filename: str, data: Any) -> Path:
        path = OUTPUT_DIR / filename
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        logger.info(f"Saved → {path}")
        return path


if __name__ == "__main__":
    gen = SyntheticDataGenerator(n_patients=500)
    paths = gen.generate_all()
    console.print("\n[bold]Generated files:[/bold]")
    for name, path in paths.items():
        console.print(f"  {name}: {path}")
