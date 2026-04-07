"""
APEX Health AI - Federated Learning Trainer
Implements FedAvg with differential privacy using Flower (flwr) + Opacus
"""
import flwr as fl
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset
import numpy as np
from typing import Dict, List, Optional, Tuple
from opacus import PrivacyEngine
from opacus.validators import ModuleValidator
import logging
import json

logger = logging.getLogger(__name__)

class AMSRiskNet(nn.Module):
    """
    Neural network for Acute Mountain Sickness risk prediction.
    Architecture: 3-layer MLP with batch normalization and dropout.
    Input: 15 physiological + omics features
    Output: Risk score [0,1]
    """
    def __init__(self, input_dim: int = 15, hidden_dims: List[int] = [128, 64, 32]):
        super().__init__()
        layers = []
        prev_dim = input_dim
        for hidden_dim in hidden_dims:
            layers.extend([
                nn.Linear(prev_dim, hidden_dim),
                nn.BatchNorm1d(hidden_dim),
                nn.ReLU(),
                nn.Dropout(0.3),
            ])
            prev_dim = hidden_dim
        layers.append(nn.Linear(prev_dim, 1))
        layers.append(nn.Sigmoid())
        self.network = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.network(x)


class AltitudeAdaptationNet(nn.Module):
    """
    Multi-task neural network for altitude adaptation prediction.
    Tasks: SpO2 at altitude, Hemoglobin change, AMS risk, EPO response
    """
    def __init__(self, input_dim: int = 20):
        super().__init__()
        # Shared backbone
        self.backbone = nn.Sequential(
            nn.Linear(input_dim, 256),
            nn.LayerNorm(256),
            nn.GELU(),
            nn.Dropout(0.2),
            nn.Linear(256, 128),
            nn.LayerNorm(128),
            nn.GELU(),
        )
        # Task-specific heads
        self.ams_head = nn.Sequential(nn.Linear(128, 32), nn.ReLU(), nn.Linear(32, 1), nn.Sigmoid())
        self.spo2_head = nn.Sequential(nn.Linear(128, 32), nn.ReLU(), nn.Linear(32, 1))
        self.hgb_head = nn.Sequential(nn.Linear(128, 32), nn.ReLU(), nn.Linear(32, 1))
        self.epo_head = nn.Sequential(nn.Linear(128, 32), nn.ReLU(), nn.Linear(32, 1))

    def forward(self, x: torch.Tensor) -> Dict[str, torch.Tensor]:
        features = self.backbone(x)
        return {
            "ams_risk": self.ams_head(features),
            "spo2_prediction": self.spo2_head(features),
            "hemoglobin_change": self.hgb_head(features),
            "epo_response": self.epo_head(features),
        }


class ApexFederatedClient(fl.client.NumPyClient):
    """
    Federated learning client implementing FedAvg with differential privacy.
    Each node runs this client on local patient data.
    """
    def __init__(
        self,
        node_id: str,
        model: nn.Module,
        train_loader: DataLoader,
        val_loader: DataLoader,
        device: str = "cpu",
        privacy_budget: float = 1.0,
        noise_multiplier: float = 1.1,
        max_grad_norm: float = 1.0,
    ):
        self.node_id = node_id
        self.model = model.to(device)
        self.train_loader = train_loader
        self.val_loader = val_loader
        self.device = device
        self.privacy_budget = privacy_budget
        self.noise_multiplier = noise_multiplier
        self.max_grad_norm = max_grad_norm
        
        # Make model compatible with Opacus
        self.model = ModuleValidator.fix(self.model)
        
        self.optimizer = optim.Adam(self.model.parameters(), lr=1e-3, weight_decay=1e-5)
        self.criterion = nn.BCELoss()
        
        # Attach differential privacy
        self.privacy_engine = PrivacyEngine()
        self.model, self.optimizer, self.train_loader = self.privacy_engine.make_private(
            module=self.model,
            optimizer=self.optimizer,
            data_loader=self.train_loader,
            noise_multiplier=noise_multiplier,
            max_grad_norm=max_grad_norm,
        )

    def get_parameters(self, config: Dict) -> List[np.ndarray]:
        return [val.cpu().numpy() for _, val in self.model.state_dict().items()]

    def set_parameters(self, parameters: List[np.ndarray]) -> None:
        params_dict = zip(self.model.state_dict().keys(), parameters)
        state_dict = {k: torch.tensor(v) for k, v in params_dict}
        self.model.load_state_dict(state_dict, strict=True)

    def fit(self, parameters: List[np.ndarray], config: Dict) -> Tuple[List[np.ndarray], int, Dict]:
        self.set_parameters(parameters)
        
        epochs = config.get("local_epochs", 3)
        self.model.train()
        
        total_loss = 0.0
        batches = 0
        
        for epoch in range(epochs):
            for X_batch, y_batch in self.train_loader:
                X_batch, y_batch = X_batch.to(self.device), y_batch.to(self.device)
                
                self.optimizer.zero_grad()
                outputs = self.model(X_batch).squeeze()
                loss = self.criterion(outputs, y_batch.float())
                loss.backward()
                self.optimizer.step()
                
                total_loss += loss.item()
                batches += 1
        
        avg_loss = total_loss / max(batches, 1)
        epsilon = self.privacy_engine.get_epsilon(delta=1e-5)
        
        logger.info(f"Node {self.node_id}: Loss={avg_loss:.4f}, ε={epsilon:.2f}")
        
        return self.get_parameters({}), len(self.train_loader.dataset), {
            "loss": avg_loss,
            "epsilon": epsilon,
            "node_id": self.node_id,
        }

    def evaluate(self, parameters: List[np.ndarray], config: Dict) -> Tuple[float, int, Dict]:
        self.set_parameters(parameters)
        self.model.eval()
        
        total_loss = 0.0
        correct = 0
        total = 0
        
        with torch.no_grad():
            for X_batch, y_batch in self.val_loader:
                X_batch, y_batch = X_batch.to(self.device), y_batch.to(self.device)
                outputs = self.model(X_batch).squeeze()
                loss = self.criterion(outputs, y_batch.float())
                total_loss += loss.item()
                
                predictions = (outputs > 0.5).float()
                correct += (predictions == y_batch).sum().item()
                total += len(y_batch)
        
        accuracy = correct / max(total, 1)
        avg_loss = total_loss / max(len(self.val_loader), 1)
        
        return avg_loss, total, {"accuracy": accuracy}


def create_federated_strategy(
    min_fit_clients: int = 3,
    min_evaluate_clients: int = 2,
    fraction_fit: float = 0.8,
) -> fl.server.strategy.Strategy:
    """Create FedAvg strategy with custom aggregation"""
    
    def fit_metrics_aggregation(metrics):
        avg_loss = np.mean([m["loss"] for _, m in metrics])
        return {"avg_loss": avg_loss}
    
    def evaluate_metrics_aggregation(metrics):
        total_examples = sum(n for n, _ in metrics)
        weighted_accuracy = sum(n * m["accuracy"] for n, m in metrics) / total_examples
        return {"accuracy": weighted_accuracy}
    
    return fl.server.strategy.FedAvg(
        fraction_fit=fraction_fit,
        fraction_evaluate=0.5,
        min_fit_clients=min_fit_clients,
        min_evaluate_clients=min_evaluate_clients,
        min_available_clients=min_fit_clients,
        fit_metrics_aggregation_fn=fit_metrics_aggregation,
        evaluate_metrics_aggregation_fn=evaluate_metrics_aggregation,
    )


def generate_synthetic_patient_data(n_samples: int = 1000) -> Tuple[np.ndarray, np.ndarray]:
    """Generate synthetic high-altitude patient data for training"""
    np.random.seed(42)
    
    # Features: [age, altitude, spo2, hr, hgb, hct, rr, temp, hif1a, epo, vegf, 
    #            birth_altitude, days_at_altitude, bmi, prev_ams]
    X = np.zeros((n_samples, 15))
    
    X[:, 0] = np.random.normal(38, 15, n_samples).clip(18, 80)   # age
    X[:, 1] = np.random.uniform(0, 8848, n_samples)               # altitude
    X[:, 2] = np.random.normal(95 - X[:, 1] * 0.003, 3, n_samples).clip(70, 100)  # spo2
    X[:, 3] = np.random.normal(75 + X[:, 1] * 0.002, 12, n_samples).clip(40, 180) # HR
    X[:, 4] = np.random.normal(14.5 + X[:, 1] * 0.001, 1.5, n_samples).clip(10, 22) # Hgb
    X[:, 5] = X[:, 4] * 3.0 + np.random.normal(0, 2, n_samples)  # Hct
    X[:, 6] = np.random.normal(16 + X[:, 1] * 0.001, 3, n_samples).clip(8, 40)   # RR
    X[:, 7] = np.random.normal(36.8, 0.5, n_samples).clip(35, 42)                 # temp
    X[:, 8] = np.random.lognormal(0, 0.5, n_samples) * (1 + X[:, 1] / 5000)      # HIF1A
    X[:, 9] = np.random.lognormal(2, 0.4, n_samples) * (1 + X[:, 1] / 6000)      # EPO
    X[:, 10] = np.random.lognormal(4.5, 0.6, n_samples)                            # VEGF
    X[:, 11] = np.random.uniform(0, 5000, n_samples)                               # birth altitude
    X[:, 12] = np.random.exponential(14, n_samples).clip(0, 365)                   # days at alt
    X[:, 13] = np.random.normal(24, 5, n_samples).clip(15, 45)                     # BMI
    X[:, 14] = np.random.binomial(1, 0.25, n_samples)                              # prev AMS
    
    # Labels: AMS occurrence
    p_ams = (
        0.30 * (X[:, 1] > 3000).astype(float) +
        0.25 * ((100 - X[:, 2]) / 20).clip(0, 1) +
        0.15 * (X[:, 14]) +
        0.15 * ((X[:, 0] - 18) / 62).clip(0, 1) +
        0.15 * (1 - X[:, 11] / 5000).clip(0, 1)
    )
    y = np.random.binomial(1, p_ams.clip(0, 1), n_samples)
    
    # Normalize
    from sklearn.preprocessing import StandardScaler
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    
    return X_scaled.astype(np.float32), y.astype(np.float32)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="APEX Federated Learning Trainer")
    parser.add_argument("--mode", choices=["server", "client"], default="server")
    parser.add_argument("--node-id", default="node-1")
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--server-address", default="[::]:8085")
    args = parser.parse_args()
    
    if args.mode == "server":
        print("Starting Federated Learning Server...")
        strategy = create_federated_strategy(min_fit_clients=2, min_evaluate_clients=1)
        fl.server.start_server(
            server_address=args.server_address,
            config=fl.server.ServerConfig(num_rounds=args.rounds),
            strategy=strategy,
        )
    else:
        print(f"Starting Federated Client: {args.node_id}")
        X, y = generate_synthetic_patient_data(800)
        split = int(0.8 * len(X))
        
        train_ds = TensorDataset(torch.FloatTensor(X[:split]), torch.FloatTensor(y[:split]))
        val_ds = TensorDataset(torch.FloatTensor(X[split:]), torch.FloatTensor(y[split:]))
        
        train_loader = DataLoader(train_ds, batch_size=32, shuffle=True)
        val_loader = DataLoader(val_ds, batch_size=64)
        
        model = AMSRiskNet(input_dim=15)
        client = ApexFederatedClient(
            node_id=args.node_id, model=model,
            train_loader=train_loader, val_loader=val_loader
        )
        
        fl.client.start_numpy_client(server_address=args.server_address, client=client)
