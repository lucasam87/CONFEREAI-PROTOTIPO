"""Cliente HTTP simples para enviar métricas ao backend.
Envia POST para /metrics. Implementado com `requests` para simplicidade.
"""
import os
import requests


class APIClient:
    def __init__(self, api_url=None):
        self.api_url = api_url or os.getenv('API_URL', 'http://backend:8000')
        self.endpoint = f"{self.api_url.rstrip('/')}/metrics"
        # Ler token opcional do ambiente. Se presente, enviar como Bearer.
        self.api_token = os.getenv('API_TOKEN')

    def send_metrics(self, payload: dict):
        headers = {}
        if self.api_token:
            headers['Authorization'] = f"Bearer {self.api_token}"

        try:
            resp = requests.post(self.endpoint, json=payload, headers=headers, timeout=5)
            resp.raise_for_status()
            return resp.json() if resp.content else {}
        except Exception as e:
            # Pequeno log; em produção, usar retry/backoff e logger estruturado
            print(f"Failed to send metrics: {e}")
            return None
