"""Configuração do Celery para agendamento (beat) e tarefas.

Este arquivo expõe a função create_celery para ser usada por workers.
"""
from celery import Celery
from .config import CELERY_BROKER_URL, CELERY_RESULT_BACKEND


def create_celery():
    celery = Celery('confereai', broker=CELERY_BROKER_URL, backend=CELERY_RESULT_BACKEND)
    # Registrar tarefas automaticamente do package app.workers
    celery.conf.beat_schedule = {
        'aggregate-every-60s': {
            'task': 'app.workers.tasks.aggregate_metrics',
            'schedule': 60.0,
        }
    }
    return celery
