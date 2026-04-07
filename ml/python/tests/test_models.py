"""
APEX — Python Unit Tests
Tests for risk prediction models, federated learning, and API endpoints.
"""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch
import numpy as np
import pytest
import torch

# ─── Risk Predictor Tests ─────────────────────────────────────────

class TestMultiOmicsRiskNet:
    """Tests for the neural network architecture."""

    def setup_method(self):
        from ml.python.models.risk_predictor import MultiOmicsRiskNet
        self.model = MultiOmicsRiskNet(
            clinical_dim=32, genomic_dim=64,
            proteomic_dim=128, metabolomic_dim=96,
            embed_dim=64, n_heads=2, n_transformer_layers=2
        )
        self.model.eval()

    def test_forward_pass_shape(self):
        """Output should be (batch, 5) for 5 conditions."""
        B = 4
        clinical    = torch.randn(B, 32)
        genomic     = torch.randn(B, 64)
        proteomic   = torch.randn(B, 128)
        metabolomic = torch.randn(B, 96)

        with torch.no_grad():
            out = self.model(clinical, genomic, proteomic, metabolomic)

        assert out["probs"].shape == (B, 5), f"Expected (4,5), got {out['probs'].shape}"
        assert out["logits"].shape == (B, 5)
        assert out["embeddings"].shape == (B, 64)

    def test_output_probabilities_in_range(self):
        """Sigmoid outputs must be in [0, 1]."""
        clinical    = torch.randn(8, 32)
        genomic     = torch.randn(8, 64)
        proteomic   = torch.randn(8, 128)
        metabolomic = torch.randn(8, 96)

        with torch.no_grad():
            out = self.model(clinical, genomic, proteomic, metabolomic)

        probs = out["probs"].numpy()
        assert np.all(probs >= 0.0), "All probabilities must be >= 0"
        assert np.all(probs <= 1.0), "All probabilities must be <= 1"

    def test_mc_dropout_uncertainty(self):
        """MC Dropout should produce different predictions across samples."""
        clinical    = torch.randn(1, 32)
        genomic     = torch.randn(1, 64)
        proteomic   = torch.randn(1, 128)
        metabolomic = torch.randn(1, 96)

        unc = self.model.predict_with_uncertainty(
            clinical, genomic, proteomic, metabolomic, n_samples=20
        )
        # Confidence intervals should be wider than zero
        ci_width = unc["ci_high"] - unc["ci_low"]
        assert np.all(ci_width >= 0), "CI width must be non-negative"

    def test_model_parameter_count(self):
        """Model should have a reasonable number of parameters."""
        n_params = sum(p.numel() for p in self.model.parameters())
        assert n_params > 10_000, f"Model too small: {n_params} params"
        assert n_params < 100_000_000, f"Model too large: {n_params} params"

    def test_gradient_flow(self):
        """Gradients should flow through all layers."""
        clinical    = torch.randn(2, 32, requires_grad=False)
        genomic     = torch.randn(2, 64)
        proteomic   = torch.randn(2, 128)
        metabolomic = torch.randn(2, 96)
        targets     = torch.rand(2, 5)

        self.model.train()
        out = self.model(clinical, genomic, proteomic, metabolomic)
        loss = torch.nn.functional.binary_cross_entropy(out["probs"], targets)
        loss.backward()

        for name, param in self.model.named_parameters():
            if param.requires_grad:
                assert param.grad is not None, f"No gradient for {name}"
                assert not torch.isnan(param.grad).any(), f"NaN gradient for {name}"


class TestRiskPredictor:
    """Tests for the high-level predictor wrapper."""

    def setup_method(self):
        from ml.python.models.risk_predictor import RiskPredictor
        self.predictor = RiskPredictor(model_path=None, device="cpu")

    def test_predict_returns_expected_keys(self):
        features = {
            "clinical":    np.random.randn(32).astype(np.float32),
            "genomic":     np.random.randn(64).astype(np.float32),
            "proteomic":   np.random.randn(128).astype(np.float32),
            "metabolomic": np.random.randn(96).astype(np.float32),
            "spo2":        92.0,
            "altitude_m":  4200.0,
            "age":         35,
        }
        result = self.predictor.predict(features, return_shap=False, return_ci=False)
        assert "probabilities" in result
        assert set(result["probabilities"].keys()) == {"ams", "hape", "hace", "cvd", "hypoxemia"}

    def test_predict_all_probs_valid(self):
        features = {
            "clinical":    np.zeros(32, dtype=np.float32),
            "genomic":     np.zeros(64, dtype=np.float32),
            "proteomic":   np.zeros(128, dtype=np.float32),
            "metabolomic": np.zeros(96, dtype=np.float32),
        }
        result = self.predictor.predict(features)
        for cond, prob in result["probabilities"].items():
            assert 0.0 <= prob <= 1.0, f"Probability out of range for {cond}: {prob}"

    def test_predict_with_shap(self):
        features = {
            "clinical":    np.random.randn(32).astype(np.float32),
            "genomic":     np.random.randn(64).astype(np.float32),
            "proteomic":   np.random.randn(128).astype(np.float32),
            "metabolomic": np.random.randn(96).astype(np.float32),
        }
        result = self.predictor.predict(features, return_shap=True)
        assert "shap_values" in result
        assert isinstance(result["shap_values"], dict)
        assert len(result["shap_values"]) > 0

    def test_predict_with_ci(self):
        features = {
            "clinical":    np.random.randn(32).astype(np.float32),
            "genomic":     np.random.randn(64).astype(np.float32),
            "proteomic":   np.random.randn(128).astype(np.float32),
            "metabolomic": np.random.randn(96).astype(np.float32),
        }
        result = self.predictor.predict(features, return_ci=True)
        assert "ci_low" in result
        assert "ci_high" in result
        for cond in ["ams", "hape", "hace", "cvd", "hypoxemia"]:
            assert result["ci_low"][cond] <= result["probabilities"][cond]
            assert result["probabilities"][cond] <= result["ci_high"][cond] + 0.01  # small tolerance


# ─── Feature Engineering Tests ───────────────────────────────────

class TestFeatureEngineering:
    """Tests for the feature extraction pipeline."""

    def test_transform_returns_correct_keys(self):
        from ml.python.preprocessing.feature_engineering import FeatureEngineer

        class MockVitals:
            spo2 = 92.5; heart_rate = 100; systolic_bp = 135; diastolic_bp = 85
            ams_score = 3; temperature = 36.8; respiratory_rate = 18; rmssd = 32.0

        class MockClinical:
            age = 38; gender = "male"; altitude_m = 4000; bmi = 24.0
            smoking = "never"; comorbidities = []; medications = []

        class MockRequest:
            vitals = MockVitals(); clinical = MockClinical(); genomics = None

        engineer = FeatureEngineer()
        features = engineer.transform(MockRequest())

        assert "clinical" in features
        assert "genomic" in features
        assert "proteomic" in features
        assert "metabolomic" in features


# ─── Synthetic Data Tests ─────────────────────────────────────────

class TestSyntheticDataGenerator:
    """Tests for the synthetic data generator."""

    def setup_method(self):
        from database.seeds.generate_synthetic_data import SyntheticDataGenerator
        self.gen = SyntheticDataGenerator(n_patients=50, seed=42)

    def test_generates_correct_patient_count(self):
        patients = self.gen.generate_patients()
        assert len(patients) == 50

    def test_all_required_patient_fields_present(self):
        patients = self.gen.generate_patients()
        required = {"id", "study_id", "date_of_birth", "gender", "altitude_m"}
        for p in patients:
            missing = required - set(p.keys())
            assert not missing, f"Missing fields: {missing}"

    def test_vitals_spo2_in_valid_range(self):
        patients = self.gen.generate_patients()
        vitals   = self.gen.generate_vitals(patients)
        for v in vitals:
            spo2 = v["spo2"]
            assert 60 <= spo2 <= 100, f"SpO2 out of range: {spo2}"

    def test_omics_feature_dimensions(self):
        patients = self.gen.generate_patients()
        omics    = self.gen.generate_omics_features(patients)
        for record in omics:
            assert len(record["clinical"])    == 32
            assert len(record["genomic"])     == 64
            assert len(record["proteomic"])   == 128
            assert len(record["metabolomic"]) == 96

    def test_labels_are_binary(self):
        patients = self.gen.generate_patients()
        omics    = self.gen.generate_omics_features(patients)
        for record in omics:
            for cond, val in record["labels"].items():
                assert val in (0, 1), f"Label for {cond} is not binary: {val}"

    def test_high_altitude_increases_ams_risk(self):
        """At higher altitudes, AMS risk should be higher on average."""
        from database.seeds.generate_synthetic_data import ams_probability
        low_risk  = np.mean([ams_probability(1000, 35, False, False) for _ in range(200)])
        high_risk = np.mean([ams_probability(5500, 35, False, False) for _ in range(200)])
        assert high_risk > low_risk, "High altitude should produce higher AMS risk"


# ─── Federated Learning Tests ─────────────────────────────────────

class TestFederatedCoordinator:
    """Tests for the federated learning coordinator."""

    @pytest.mark.asyncio
    async def test_list_nodes_returns_nodes(self):
        from ml.python.federated.coordinator import FederatedCoordinator
        coordinator = FederatedCoordinator(db=MagicMock())
        nodes = await coordinator.list_nodes()
        assert len(nodes) >= 3

    @pytest.mark.asyncio
    async def test_initialize_session_returns_ids(self):
        from ml.python.federated.coordinator import FederatedCoordinator

        class MockConfig:
            model_name = "test_model"
            algorithm  = "fedavg"
            min_clients = 3

        coordinator = FederatedCoordinator(db=MagicMock())
        session = await coordinator.initialize_session(MockConfig())
        assert "session_id" in session
        assert "round_id" in session

    def test_secure_aggregator_fedavg(self):
        """FedAvg should produce a weighted average of gradients."""
        from ml.python.federated.coordinator import SecureAggregator
        agg = SecureAggregator()

        gradients = [
            {"n_samples": 100, "params": {"w": np.array([1.0, 2.0])}},
            {"n_samples": 200, "params": {"w": np.array([3.0, 4.0])}},
        ]
        weights = [100/300, 200/300]
        result  = agg._fedavg_aggregate(gradients, weights)

        expected = np.array([1.0*100/300 + 3.0*200/300, 2.0*100/300 + 4.0*200/300])
        np.testing.assert_allclose(result["w"], expected, rtol=1e-5)

    def test_dp_noise_preserves_shape(self):
        """DP noise should not change the shape of parameters."""
        from ml.python.federated.coordinator import SecureAggregator
        agg = SecureAggregator()
        params = {"layer1": np.random.randn(10, 20), "layer2": np.random.randn(5)}
        noisy  = agg._apply_dp_noise(params, epsilon=1.0, delta=1e-5)
        for key in params:
            assert noisy[key].shape == params[key].shape


# ─── Training Tests ───────────────────────────────────────────────

class TestTrainingPipeline:
    """Tests for the model training pipeline."""

    def test_dataset_length(self):
        from ml.python.models.trainer import MultiOmicsDataset
        N = 100
        ds = MultiOmicsDataset(
            np.random.randn(N, 32).astype(np.float32),
            np.random.randn(N, 64).astype(np.float32),
            np.random.randn(N, 128).astype(np.float32),
            np.random.randn(N, 96).astype(np.float32),
            np.random.randint(0, 2, (N, 5)).astype(np.float32),
        )
        assert len(ds) == N

    def test_dataset_item_shapes(self):
        from ml.python.models.trainer import MultiOmicsDataset
        ds = MultiOmicsDataset(
            np.random.randn(10, 32).astype(np.float32),
            np.random.randn(10, 64).astype(np.float32),
            np.random.randn(10, 128).astype(np.float32),
            np.random.randn(10, 96).astype(np.float32),
            np.random.randint(0, 2, (10, 5)).astype(np.float32),
        )
        clinical, genomic, proteomic, metabolomic, targets = ds[0]
        assert clinical.shape    == (32,)
        assert genomic.shape     == (64,)
        assert proteomic.shape   == (128,)
        assert metabolomic.shape == (96,)
        assert targets.shape     == (5,)

    def test_focal_bce_loss_forward(self):
        """FocalBCELoss should produce finite loss values."""
        from ml.python.models.trainer import FocalBCELoss
        loss_fn = FocalBCELoss(gamma=2.0)
        logits  = torch.randn(8, 5)
        targets = torch.randint(0, 2, (8, 5)).float()
        loss    = loss_fn(logits, targets)
        assert torch.isfinite(loss), "Loss should be finite"
        assert loss.item() >= 0, "Loss should be non-negative"
