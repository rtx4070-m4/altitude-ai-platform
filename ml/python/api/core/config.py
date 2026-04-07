"""APEX ML API — Configuration."""
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)
    APP_NAME:      str  = "APEX ML API"
    VERSION:       str  = "1.0.0"
    DEBUG:         bool = False
    DATABASE_URL:  str  = "postgresql+asyncpg://apex:apex_secret_2025@localhost:5432/apex_health"
    DB_POOL_SIZE:  int  = 20
    REDIS_URL:     str  = "redis://:redis_secret_2025@localhost:6379"
    CACHE_TTL_SECONDS: int = 300
    INFLUX_URL:    str  = "http://localhost:8086"
    INFLUX_TOKEN:  str  = "apex-super-secret-token"
    INFLUX_ORG:    str  = "apex-research"
    INFLUX_BUCKET: str  = "health_metrics"
    MODEL_PATH:    str  = "./models/saved"
    FEDERATED_MIN_CLIENTS: int = 3
    FEDERATED_ROUNDS:      int = 50
    PRIVACY_EPSILON: float = 1.0
    PRIVACY_DELTA:   float = 1e-5
    MAX_GRAD_NORM:   float = 1.0
    JWT_SECRET:      str   = "super_long_jwt_secret_key_2025_apex_platform"
    JWT_ALGORITHM:   str   = "HS256"
    JWT_EXPIRY_HOURS: int  = 24
    CORS_ORIGINS:    List[str] = ["http://localhost:3000","http://localhost:8000"]
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    JULIA_BINARY:    str = "julia"
    JULIA_PROJECT:   str = "../../julia-compute"
    SIMULATION_TIMEOUT_SECONDS: int = 300

@lru_cache
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
