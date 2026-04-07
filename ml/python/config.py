from pydantic_settings import BaseSettings
from typing import Optional
import os

class Settings(BaseSettings):
    environment: str = "development"
    port: int = 8000
    workers: int = 4
    debug: bool = False
    database_url: str = "postgresql://apex:apex_secret@localhost:5432/apex_health"
    redis_url: str = "redis://localhost:6379"
    models_dir: str = "./saved_models"
    data_dir: str = "./data"
    mlflow_tracking_uri: str = "http://localhost:5000"
    federated_min_clients: int = 3
    federated_rounds: int = 100
    privacy_budget: float = 1.0
    noise_multiplier: float = 1.1
    max_grad_norm: float = 1.0
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

settings = Settings()
