import json
import time
from datetime import datetime

import redis
import pytest

from app.core.config import REDIS_URL
from app.core.database import SessionLocal, init_db
from app.models.session_metrics import SessionMetrics
from app.workers.tasks import aggregate_metrics


@pytest.fixture(scope='module')
def redis_client():
    client = redis.from_url(REDIS_URL)
    # ensure clean state
    client.delete('metrics_buffer')
    yield client
    client.delete('metrics_buffer')


@pytest.fixture(scope='module')
def db_session():
    # ensure tables exist
    init_db()
    db = SessionLocal()
    yield db
    db.close()


def make_metric(i):
    return {
        'timestamp': datetime.utcnow().isoformat() + 'Z',
        'teacher_id': 'TST01',
        'metrics': {
            'attention_score': round(0.1 + 0.01 * i, 3),
            'num_hands_detected': i % 3,
        }
    }


def test_aggregate_task_persists_metrics(redis_client, db_session):
    # Insert 10 simulated metrics into Redis buffer
    for i in range(10):
        redis_client.rpush('metrics_buffer', json.dumps(make_metric(i)))

    # Ensure buffer has expected length
    assert redis_client.llen('metrics_buffer') == 10

    # Call the Celery task synchronously (it will read and delete the buffer)
    res = aggregate_metrics()

    assert res['status'] == 'ok'
    assert res['aggregated']['count'] == 10

    # Give DB a brief moment (should be immediate since task runs in-process)
    time.sleep(0.5)

    # Verify a SessionMetrics row for teacher_id TST01 exists
    row = db_session.query(SessionMetrics).filter(SessionMetrics.teacher_id == 'TST01').order_by(SessionMetrics.id.desc()).first()
    assert row is not None, 'SessionMetrics row was not created'
    assert row.engagement_score is not None
    assert 'attention_score' in row.aggregated_json
