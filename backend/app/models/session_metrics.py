"""Modelo SQLAlchemy para SessionMetrics"""
from sqlalchemy import Column, Integer, String, DateTime, Float, Text
from ..core.database import Base
from datetime import datetime

class SessionMetrics(Base):
    __tablename__ = 'session_metrics'

    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(String(64), index=True, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    aggregated_json = Column(Text, nullable=False)
    engagement_score = Column(Float, nullable=True)
    summary_text = Column(Text, nullable=True)
