"""Simula chamada a uma API de IA (LLM) — gera engagement_score e summary

No MVP fazemos uma simulação determinística a partir dos valores agregados.
"""
import random


def interpret_metrics(aggregated: dict):
    # Exemplo: média simples das métricas existentes
    by_metric = aggregated.get('by_metric', {})
    if not by_metric:
        score = 0.5
    else:
        # combinar métricas com pesos simples
        weights = {
            'posture_score': 0.4,
            'gesture_intensity': 0.2,
            'movement_activity': 0.2,
            'facial_expressiveness': 0.2
        }
        score = 0.0
        total_w = 0.0
        for k, v in by_metric.items():
            w = weights.get(k, 0.1)
            score += v * w
            total_w += w
        score = score / total_w if total_w > 0 else 0.5

    score = round(float(score), 3)
    # Geração de resumo simples
    if score >= 0.7:
        summary = 'O professor demonstrou engajamento alto e postura consistente.'
    elif score >= 0.4:
        summary = 'Engajamento moderado; atenção em manter postura base e dinamismo.'
    else:
        summary = 'Engajamento baixo; recomenda-se feedback e ajustes de postura/dinâmica.'

    return {'engagement_score': score, 'summary': summary}
