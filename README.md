# ConfereAI — MVP

Projeto de referência para o MVP do ConfereAI.

Estrutura mínima criada para rodar:

- agent_local: captura de vídeo (Mediapipe + OpenCV) — processa frames localmente e envia métricas JSON para o backend.
- backend: FastAPI + Redis + PostgreSQL + Celery para agregação periódica e persistência.

Como usar (resumo):

1. Rodar `docker-compose up --build` (requer Docker)
2. O agente (`agent`) envia métricas simuladas a cada segundo para `http://backend:8000/metrics`.
3. O backend armazena os dados em buffer (Redis). A cada 60s, o Celery Beat agrega e gera um relatório simulado que é salvo no PostgreSQL.

Observações de privacidade:

- Frames de vídeo não são salvos em disco.
- O agente envia apenas métricas numéricas (JSON).

Autenticação entre agent e backend:

- Para o MVP implementamos um token simples via header Authorization: Bearer <API_TOKEN>.
- No `docker-compose.yml` a variável `API_TOKEN` foi adicionada para `backend` e `agent`.
- Em produção prefira um segredo armazenado com segurança (vault) ou mTLS.
  Autenticação por professor (mapeada):
- Agora suportamos `TEACHER_TOKENS` no backend: um JSON com mapeamento `{ "TCH001": "token1", "TCH002": "token2" }`.
- O agente envia seu token via `API_TOKEN` e configura `TEACHER_ID` (variável de ambiente) — o backend valida que o token enviado corresponde ao `teacher_id` do payload.
- Se `TEACHER_TOKENS` não estiver definido, o backend aceita `API_TOKEN` único para compatibilidade. Se nenhum token for configurado, o backend opera em modo permissivo (desaconselhado em produção).

Próximos passos:

- Implementar calibração de câmera e afinar métricas de postura.
- Adicionar autenticação entre agente e backend (ex: token ou mTLS).
