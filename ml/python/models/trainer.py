"""
APEX — Model Training Pipeline
Comprehensive training loop with early stopping, LR scheduling,
calibration, and experiment tracking.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score,
    roc_auc_score,
    f1_score,
    brier_score_loss,
)
from sklearn.model_selection import StratifiedKFold
from torch.utils.data import DataLoader, TensorDataset
from loguru import logger
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn

from ml.python.models.risk_predictor import MultiOmicsRiskNet


# ─── Training Configuration ──────────────────────────────────────

@dataclass
class TrainingConfig:
    # Model
    model_name: str = "ams_risk_v2"
    clinical_dim: int = 32
    genomic_dim: int = 64
    proteomic_dim: int = 128
    metabolomic_dim: int = 96
    embed_dim: int = 128
    n_heads: int = 4
    n_transformer_layers: int = 3
    dropout: float = 0.15

    # Training
    epochs: int = 100
    batch_size: int = 64
    learning_rate: float = 1e-3
    weight_decay: float = 1e-4
    gradient_clip: float = 1.0
    warmup_epochs: int = 5

    # Early stopping
    patience: int = 15
    min_delta: float = 1e-4

    # Loss
    pos_weight: Optional[float] = None  # For class imbalance
    focal_gamma: float = 2.0           # Focal loss gamma

    # Validation
    n_folds: int = 5
    val_fraction: float = 0.2

    # Output
    output_dir: str = "./models/saved"
    experiment_name: str = field(default_factory=lambda: f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    log_every_n_steps: int = 10

    # Hardware
    device: str = "auto"  # "auto", "cpu", "cuda", "mps"
    num_workers: int = 4
    pin_memory: bool = True


# ─── Focal Loss ───────────────────────────────────────────────────

class FocalBCELoss(nn.Module):
    """Binary focal loss for handling class imbalance in multi-label setting."""

    def __init__(self, gamma: float = 2.0, pos_weight: Optional[torch.Tensor] = None):
        super().__init__()
        self.gamma = gamma
        self.pos_weight = pos_weight

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        bce = F.binary_cross_entropy_with_logits(
            logits, targets, pos_weight=self.pos_weight, reduction="none"
        )
        probs = torch.sigmoid(logits)
        pt = targets * probs + (1 - targets) * (1 - probs)
        focal_weight = (1 - pt) ** self.gamma
        loss = (focal_weight * bce).mean()
        return loss


import torch.nn.functional as F


# ─── Multi-Omics Dataset ──────────────────────────────────────────

class MultiOmicsDataset(torch.utils.data.Dataset):
    """
    PyTorch dataset for multi-omics inputs.
    Each sample has: clinical, genomic, proteomic, metabolomic features + multi-label targets.
    """

    def __init__(
        self,
        clinical: np.ndarray,
        genomic: np.ndarray,
        proteomic: np.ndarray,
        metabolomic: np.ndarray,
        targets: np.ndarray,
    ):
        assert len(clinical) == len(targets), "Feature and label length mismatch"
        self.clinical     = torch.FloatTensor(clinical)
        self.genomic      = torch.FloatTensor(genomic)
        self.proteomic    = torch.FloatTensor(proteomic)
        self.metabolomic  = torch.FloatTensor(metabolomic)
        self.targets      = torch.FloatTensor(targets)

    def __len__(self) -> int:
        return len(self.targets)

    def __getitem__(self, idx: int):
        return (
            self.clinical[idx],
            self.genomic[idx],
            self.proteomic[idx],
            self.metabolomic[idx],
            self.targets[idx],
        )


# ─── Trainer ─────────────────────────────────────────────────────

class MultiOmicsTrainer:
    """Full training pipeline for MultiOmicsRiskNet."""

    CONDITIONS = MultiOmicsRiskNet.CONDITIONS

    def __init__(self, config: TrainingConfig):
        self.config = config

        # Device selection
        if config.device == "auto":
            if torch.cuda.is_available():
                self.device = torch.device("cuda")
            elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
                self.device = torch.device("mps")
            else:
                self.device = torch.device("cpu")
        else:
            self.device = torch.device(config.device)

        logger.info(f"Training device: {self.device}")

        # Output directory
        self.output_dir = Path(config.output_dir) / config.experiment_name
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Metrics history
        self.history: Dict[str, List] = {
            "train_loss": [], "val_loss": [],
            **{f"val_auc_{c}": [] for c in self.CONDITIONS},
            "val_auc_mean": [],
            "lr": [],
        }

    def build_model(self) -> MultiOmicsRiskNet:
        c = self.config
        return MultiOmicsRiskNet(
            clinical_dim=c.clinical_dim,
            genomic_dim=c.genomic_dim,
            proteomic_dim=c.proteomic_dim,
            metabolomic_dim=c.metabolomic_dim,
            embed_dim=c.embed_dim,
            n_heads=c.n_heads,
            n_transformer_layers=c.n_transformer_layers,
            dropout=c.dropout,
        ).to(self.device)

    def train(
        self,
        train_dataset: MultiOmicsDataset,
        val_dataset: Optional[MultiOmicsDataset] = None,
    ) -> Dict[str, Any]:
        """
        Main training loop.

        Returns:
            Dict with best metrics, model path, and training history.
        """
        model = self.build_model()
        n_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
        logger.info(f"Model parameters: {n_params:,}")

        # Compute class weights for focal loss
        pos_weight = self._compute_pos_weight(train_dataset)
        criterion = FocalBCELoss(gamma=self.config.focal_gamma, pos_weight=pos_weight)

        optimizer = optim.AdamW(
            model.parameters(),
            lr=self.config.learning_rate,
            weight_decay=self.config.weight_decay,
        )

        scheduler = optim.lr_scheduler.OneCycleLR(
            optimizer,
            max_lr=self.config.learning_rate,
            epochs=self.config.epochs,
            steps_per_epoch=len(train_dataset) // self.config.batch_size + 1,
            pct_start=self.config.warmup_epochs / self.config.epochs,
        )

        train_loader = DataLoader(
            train_dataset,
            batch_size=self.config.batch_size,
            shuffle=True,
            num_workers=self.config.num_workers,
            pin_memory=self.config.pin_memory and str(self.device) != "cpu",
        )

        val_loader = DataLoader(
            val_dataset,
            batch_size=self.config.batch_size * 2,
            shuffle=False,
            num_workers=self.config.num_workers,
        ) if val_dataset else None

        best_val_auc = -float("inf")
        best_epoch = 0
        patience_counter = 0
        best_state = None

        with Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total}"),
            TimeElapsedColumn(),
        ) as progress:
            task = progress.add_task("Training", total=self.config.epochs)

            for epoch in range(1, self.config.epochs + 1):
                # ── Train phase ──────────────────────────────────
                train_loss = self._train_epoch(model, train_loader, criterion, optimizer, scheduler)
                self.history["train_loss"].append(train_loss)
                self.history["lr"].append(optimizer.param_groups[0]["lr"])

                # ── Validation phase ─────────────────────────────
                if val_loader:
                    val_metrics = self._eval_epoch(model, val_loader)
                    self.history["val_loss"].append(val_metrics["loss"])
                    mean_auc = val_metrics["auc_mean"]
                    self.history["val_auc_mean"].append(mean_auc)
                    for c in self.CONDITIONS:
                        self.history[f"val_auc_{c}"].append(val_metrics[f"auc_{c}"])

                    # ── Early stopping ───────────────────────────
                    if mean_auc > best_val_auc + self.config.min_delta:
                        best_val_auc = mean_auc
                        best_epoch = epoch
                        patience_counter = 0
                        best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}
                        logger.debug(f"Epoch {epoch}: New best AUC={mean_auc:.4f}")
                    else:
                        patience_counter += 1
                        if patience_counter >= self.config.patience:
                            logger.info(f"Early stopping at epoch {epoch} (best={best_epoch})")
                            break

                    progress.update(
                        task, advance=1,
                        description=f"Epoch {epoch} | train_loss={train_loss:.4f} | val_auc={mean_auc:.4f}"
                    )
                else:
                    progress.update(task, advance=1, description=f"Epoch {epoch} | train_loss={train_loss:.4f}")

        # ── Restore best model ────────────────────────────────────
        if best_state:
            model.load_state_dict(best_state)

        # ── Final evaluation ──────────────────────────────────────
        final_metrics = {}
        if val_loader:
            final_metrics = self._eval_epoch(model, val_loader)
            logger.info(
                f"Training complete | best_epoch={best_epoch} | "
                f"best_val_auc={best_val_auc:.4f} | "
                f"final_metrics={json.dumps({k: round(v, 4) for k, v in final_metrics.items() if isinstance(v, float)})}"
            )

        # ── Save model ────────────────────────────────────────────
        model_path = self._save_checkpoint(model, best_val_auc, final_metrics)

        return {
            "model_path": str(model_path),
            "best_epoch": best_epoch,
            "best_val_auc": best_val_auc,
            "final_metrics": final_metrics,
            "history": self.history,
            "n_params": n_params,
        }

    def _train_epoch(
        self,
        model: MultiOmicsRiskNet,
        loader: DataLoader,
        criterion: nn.Module,
        optimizer: optim.Optimizer,
        scheduler,
    ) -> float:
        model.train()
        total_loss = 0.0

        for clinical, genomic, proteomic, metabolomic, targets in loader:
            clinical    = clinical.to(self.device)
            genomic     = genomic.to(self.device)
            proteomic   = proteomic.to(self.device)
            metabolomic = metabolomic.to(self.device)
            targets     = targets.to(self.device)

            optimizer.zero_grad()
            out = model(clinical, genomic, proteomic, metabolomic)
            loss = criterion(out["logits"], targets)
            loss.backward()

            nn.utils.clip_grad_norm_(model.parameters(), self.config.gradient_clip)
            optimizer.step()
            scheduler.step()

            total_loss += loss.item() * len(targets)

        return total_loss / len(loader.dataset)

    def _eval_epoch(self, model: MultiOmicsRiskNet, loader: DataLoader) -> Dict[str, float]:
        model.eval()
        all_logits, all_probs, all_targets = [], [], []
        total_loss = 0.0
        criterion = nn.BCEWithLogitsLoss()

        with torch.no_grad():
            for clinical, genomic, proteomic, metabolomic, targets in loader:
                clinical    = clinical.to(self.device)
                genomic     = genomic.to(self.device)
                proteomic   = proteomic.to(self.device)
                metabolomic = metabolomic.to(self.device)
                targets_d   = targets.to(self.device)

                out = model(clinical, genomic, proteomic, metabolomic)
                loss = criterion(out["logits"], targets_d)
                total_loss += loss.item() * len(targets)

                all_logits.append(out["logits"].cpu().numpy())
                all_probs.append(out["probs"].cpu().numpy())
                all_targets.append(targets.numpy())

        all_probs   = np.vstack(all_probs)
        all_targets = np.vstack(all_targets)

        metrics = {"loss": total_loss / len(loader.dataset)}

        # Per-condition AUC
        aucs = []
        for i, cond in enumerate(self.CONDITIONS):
            if all_targets[:, i].sum() > 0:
                auc = roc_auc_score(all_targets[:, i], all_probs[:, i])
                auprc = average_precision_score(all_targets[:, i], all_probs[:, i])
                metrics[f"auc_{cond}"] = auc
                metrics[f"auprc_{cond}"] = auprc
                aucs.append(auc)

        metrics["auc_mean"] = np.mean(aucs) if aucs else 0.0
        metrics["auprc_mean"] = np.mean([metrics.get(f"auprc_{c}", 0) for c in self.CONDITIONS])

        return metrics

    def _compute_pos_weight(self, dataset: MultiOmicsDataset) -> Optional[torch.Tensor]:
        """Compute positive class weights for focal loss."""
        targets = dataset.targets.numpy()
        pos = targets.sum(axis=0)
        neg = len(targets) - pos
        weights = np.where(pos > 0, neg / np.maximum(pos, 1), 1.0)
        return torch.FloatTensor(weights).to(self.device)

    def _save_checkpoint(self, model: MultiOmicsRiskNet, best_auc: float, metrics: Dict) -> Path:
        path = self.output_dir / "best_model.pt"
        torch.save({
            "model_state_dict": model.state_dict(),
            "version": f"1.0.0-{self.config.experiment_name}",
            "model_id": None,
            "config": {k: v for k, v in vars(self.config).items()},
            "metrics": metrics,
            "best_auc": best_auc,
            "conditions": self.CONDITIONS,
            "saved_at": datetime.utcnow().isoformat(),
        }, path)

        # Also save training history
        history_path = self.output_dir / "history.json"
        with open(history_path, "w") as f:
            json.dump(self.history, f, indent=2)

        logger.info(f"Checkpoint saved: {path}")
        return path
