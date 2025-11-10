# ConfereAI — Especificação (requisitos, APIs, envs, critérios)

Data: 2025-11-09

Este documento consolida o que o ConfereAI deve fazer: objetivos, contratos de API, variáveis de ambiente, critérios de aceitação e casos de teste.

---

## 1. Visão geral
O ConfereAI é um sistema local para captura e análise leve de comportamento de professores (pose, mãos, face) que:
- captura vídeo por webcam no host (frames não são persistidos),
- extrai métricas numéricas e opcionalmente landmarks reduzidos (raw_landmarks),
- envia payloads JSON para o backend via POST /metrics,
- bufferiza eventos em Redis, agrega via Celery e persiste agregados em Postgres,
- exibe dados em tempo real num frontend React com overlay de landmarks e log de eventos,
- preserva privacidade por padrão (raw_landmarks opt-in).

---

## 2. Atores
- Agente local: processo Python rodando no host que captura webcam e envia métricas.
- Backend: FastAPI que recebe métricas e expõe /metrics/latest.
- Redis: buffer/queue `metrics_buffer`.
- Celery worker + scheduler: agrega e persiste em Postgres.
- Frontend (React): consome /metrics/latest e desenha overlay + log de eventos.
- Operador: inicia serviços, autoriza câmera e observa dashboard.

---

## 3. Objetivos funcionais (alto nível)
1. Capturar frames da webcam a ~1 Hz (configurável).
2. Extrair heurísticas numéricas: postura, atividade de movimento, intensidade de gestos, expressividade facial (sorriso, boca aberta, piscada), contagem/agregação de eventos.
3. Opcionalmente calcular e enviar `raw_landmarks` (pose, hands, face) se variáveis permitirem.
4. Enviar JSON POST /metrics ao backend com Authorization Bearer token.
5. Backend enfileira métricas em Redis — frames brutos não são persistidos.
6. Celery consome Redis, agrega métricas por sessão/intervalo e salva em Postgres.
7. Frontend consulta /metrics/latest e atualiza overlay e log de eventos.
8. Auditoria mínima: logs de ingestão com ID do teacher/session e timestamps (sem imagens armazenadas).

---

## 4. Requisitos funcionais detalhados
1. Agente de captura
   - Abrir webcam com OpenCV; testar múltiplos backends (DSHOW preferido no Windows).
   - Modos: REAL (AGENT_USE_WEBCAM_ONLY=true) e SIMULADO.
   - Variável: AGENT_FALLBACK_TO_SIMULATE (true|false).
2. Processamento por frame
   - Se MediaPipe disponível: extrair landmarks e calcular heurísticas.
   - Sem MediaPipe: gerar métricas sintéticas (somente para dev).
   - AGENT_INCLUDE_RAW_LANDMARKS controla envio de `raw_landmarks`.
3. Payload e envio
   - POST /metrics: JSON com schema definido (seção 6).
   - Re-tentativa simples em falhas transitórias.
4. Backend
   - Autenticação via Authorization: Bearer <API_TOKEN>.
   - POST /metrics valida e empurra para Redis.
   - GET /metrics/latest retorna último item agregado.
5. Buffer/Agregação
   - Redis lista `metrics_buffer`.
   - Celery agrega em intervalo (ex.: 60s) e escreve em Postgres.
6. Frontend
   - Poll /metrics/latest a cada 1s (ou WebSocket no futuro).
   - Mostrar badge SIMULADO/REAIS.
   - Preview local opcional (não enviado ao servidor).
   - Detectar eventos básicos (sorriso, boca aberta, piscada, braço erguido) e exibir log.
7. Privacidade
   - Frames NUNCA persistidos.
   - raw_landmarks = opt-in (AGENT_INCLUDE_RAW_LANDMARKS=false por padrão).

---

## 5. Requisitos não funcionais
- Latência: captura → disponibilidade no /metrics/latest <= 5s.
- Tolerância: agente deve falhar graciosamente (fallback ou alertas).
- Segurança: autenticação; HTTPS em produção.
- Escalabilidade: Redis + Celery para scaling.
- Portabilidade: agente preferencialmente host no Windows para webcam; container para serviços sem webcam.

---

## 6. Contrato de API / Formato dos dados

POST /metrics
- Headers:
  - Authorization: Bearer <API_TOKEN>
  - Content-Type: application/json
- Body JSON (exemplo):

{
  "teacher_id": "TCH001",
  "timestamp_iso": "2025-11-09T12:34:56.789Z",
  "simulated": false,
  "fps": 1,
  "metrics": {
    "posture_score": 0.87,
    "gesture_intensity": 0.42,
    "movement_activity": 0.05,
    "facial_expressiveness": 0.33,
    "smile_score": 0.95,
    "mouth_open": 0.02,
    "blink_left": false,
    "blink_right": false
  },
  "raw_landmarks": {
    "pose": [[0.5,0.5,0.0], ...],
    "hands": { "left": [[x,y,z],...], "right": [[x,y,z],...] },
    "face": [[x,y,z], ...]
  },
  "frame_id": "uuid-or-seq"
}

Response: 201 Created (ok) ou 4xx/5xx.

GET /metrics/latest
- Headers: Authorization
- Response: última métrica agregada (pode incluir raw_landmarks se presente)

---

## 7. Variáveis de ambiente principais
- API_URL
- API_TOKEN
- TEACHER_ID
- AGENT_USE_WEBCAM_ONLY (true|false)
- AGENT_INCLUDE_RAW_LANDMARKS (true|false)
- AGENT_FALLBACK_TO_SIMULATE (true|false)
- CAPTURE_BACKENDS (opcional)

---

## 8. Cenários operacionais (resumo)
1. Subir backend + db + redis + celery via docker-compose.
2. No host Windows, criar `.venv311` com Python 3.11 e instalar mediapipe.
3. Exportar envs (API_URL, API_TOKEN, TEACHER_ID, AGENT_INCLUDE_RAW_LANDMARKS=true, AGENT_USE_WEBCAM_ONLY=true, AGENT_FALLBACK_TO_SIMULATE=false).
4. Rodar agente no venv (foreground).
5. Rodar frontend (dev ou container).
6. Observar badge/overlay/log no dashboard.

---

## 9. Critérios de aceitação
- Agent com MediaPipe e câmera envia `simulated: false` e `raw_landmarks` quando configurado.
- GET /metrics/latest retorna item com timestamp < 5s.
- Frontend mostra badge "REAIS" e desenha linhas de pose coerentes.
- Redis `metrics_buffer` contém entradas recentes.
- Celery grava agregados na tabela `session_metrics` após o intervalo configurado.

---

## 10. Casos de borda e tratamento
- Câmera não disponível: se AGENT_FALLBACK_TO_SIMULATE=false -> log de erro e tentativas; não mudar para simulado automaticamente.
- MediaPipe ausente: fallback sintético para dev.
- Token inválido: backend retorna 401; agente loga e re-tenta se configurado.
- Alta latência: enfileirar e re-tentar sem bloquear captura.
- Dados inválidos: backend descarta e conta erro.

---

## 11. Testes e verificação
- Test unitário: `mediapipe_processor` com landmarks sintéticos.
- Test integração: agente (simulado) envia N mensagens -> backend aceita -> redis tem N itens -> celery processa.
- Smoke manual: seguir `START_FROM_ZERO_RUNBOOK.md` Etapas 1–7.

---

## 12. Segurança e privacidade
- Frames nunca armazenados.
- raw_landmarks opt-in e documentado.
- Logs com tokens mascarados.
- HTTPS e rotação de tokens em produção.

---

## 13. Próximos passos recomendados
1. Criar `start_local_env.ps1` para automatizar setup do venv e start do agent (posso gerar).
2. Gerar JSON Schema para /metrics e incluir validação no backend.
3. Adicionar testes de integração e CI (modo simulado).
4. UX: contador de pontos de pose em real-time.
5. Considerar WebSocket para reduzir latência.

---

Arquivo gerado automaticamente por ferramenta de apoio — indique se quer alterações no conteúdo, nomenclatura ou local do arquivo.
