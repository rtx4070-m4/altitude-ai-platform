"""Prediction ORM model stub."""
from sqlalchemy import Column, String, DateTime, Float, JSON
from sqlalchemy.dialects.postgresql import UUID
from api.core.database import Base
import uuid

class PredictionRecord(Base):
    __tablename__ = "predictions"
    id               = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    patient_id       = Column(UUID(as_uuid=True))
    model_id         = Column(UUID(as_uuid=True))
    prediction_type  = Column(String)
    score            = Column(Float)
    risk_level       = Column(String)
    confidence       = Column(Float, nullable=True)
    shap_values      = Column(JSON)
    input_features   = Column(JSON)
    predicted_at     = Column(DateTime)
