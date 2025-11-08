"""Endpoints de relatório
- GET /reports/latest?teacher_id=...
- GET /reports/history?teacher_id=...

Retornam dados salvos no PostgreSQL (modelo SessionMetrics).
"""
from fastapi import APIRouter, HTTPException, Query
from ..core.database import SessionLocal
from ..models.session_metrics import SessionMetrics

router = APIRouter()


@router.get('/reports/latest')
def get_latest(teacher_id: str = Query(...)):
    db = SessionLocal()
    try:
        row = db.query(SessionMetrics).filter(SessionMetrics.teacher_id == teacher_id).order_by(SessionMetrics.timestamp.desc()).first()
        if not row:
            raise HTTPException(status_code=404, detail='not found')
        return {
            'teacher_id': row.teacher_id,
            'timestamp': row.timestamp.isoformat(),
            'engagement_score': row.engagement_score,
            'summary_text': row.summary_text,
            'aggregated_json': row.aggregated_json
        }
    finally:
        db.close()


@router.get('/reports/history')
def get_history(teacher_id: str = Query(...)):
    db = SessionLocal()
    try:
        rows = db.query(SessionMetrics).filter(SessionMetrics.teacher_id == teacher_id).order_by(SessionMetrics.timestamp.desc()).all()
        return [
            {
                'id': r.id,
                'timestamp': r.timestamp.isoformat(),
                'engagement_score': r.engagement_score,
                'summary_text': r.summary_text,
            } for r in rows
        ]
    finally:
        db.close()
