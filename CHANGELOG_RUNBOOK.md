# ConfereAI — Resumo de Mudanças e Runbook

Data: 2025-11-09

Objetivo: documentar, de forma curta e prática, o que estamos usando no MVP local, o que deixamos de usar (ou não recomendamos), como rodar localmente com webcam real, e onde as últimas mudanças foram aplicadas — para você não ficar perdido.

---

## 1) Visão geral rápida

Este repositório contém um MVP local composto por:
- Backend: FastAPI (uvicorn) que expõe endpoints `/metrics` e `/metrics/latest`.
- Buffer/Coordenação: Redis (lista `metrics_buffer`).
- Agregação/periódicos: Celery worker + beat que consome Redis e persiste agregados em Postgres.
- Banco: Postgres (tabela `session_metrics`).
- Agent (agente de captura local): código Python em `agent_local/` que usa OpenCV (e MediaPipe quando disponível) para extrair métricas e enviar para o backend.
- Frontend: React + Vite (`frontend-react/`) com componente `LiveMonitorClean.tsx` que consome `/metrics/latest` e desenha landmarks/overlay.

Últimas alterações focaram em:
- Fazer o agente rodar com webcam real no Windows (resolver MSMF/DSHOW), adicionar fallback/controle por variáveis de ambiente, e permitir envio de `raw_landmarks`.
- Tornar o frontend capaz de mostrar se os dados são SIMULADOS ou REAIS e permitir preview local da webcam como feedback visual.

---

## 2) O que estamos usando agora (status: ativo)

Componentes e como rodar (resumido):

- Backend (FastAPI)
  - Local: `docker-compose up -d backend db redis worker scheduler`
  - Endpoint principal: `http://localhost:8000` (POST `/metrics`, GET `/metrics/latest`).

- Redis
  - Buffer/lista usada: `metrics_buffer`.
  - Comandos úteis: `docker-compose exec redis redis-cli LLEN metrics_buffer` e `LRANGE metrics_buffer -5 -1`.

- Postgres
  - A persistência agregada é feita em `session_metrics`.

- Celery (worker e beat)
  - Executando via docker-compose como `worker` e `scheduler`.

- Agent local (agente de captura) — agora rodamos no host (não em container) para acesso à webcam
  - Local principal: `agent_local/` (python)
  - Recomendado: rodar com Python 3.11 em um venv criado em `.venv311` (ou outro venv com mediapipe instalado).
  - Comandos (exemplo usado neste fluxo):
    - Instalar Python 3.11 (winget) — já feito no seu ambiente.
    - Criar venv: `py -3.11 -m venv .venv311`
    - Instalar dependências (dentro do venv): `pip install -r agent_local/requirements.txt mediapipe`
    - Rodar agent (interativo):
      ```powershell
      cd "C:\Users\lucas\Documents\confereai-proto\confereai"
      $env:API_URL='http://localhost:8000'
      $env:API_TOKEN='confereai-token'
      $env:TEACHER_ID='TCH001'
      $env:AGENT_INCLUDE_RAW_LANDMARKS='true'
      $env:AGENT_USE_WEBCAM_ONLY='true'
      $env:AGENT_FALLBACK_TO_SIMULATE='false'
      & ".\.venv311\Scripts\python.exe" -u agent_local/main.py
      ```
    - Observação: rodar interativamente (não em background) é importante no Windows para acesso à câmera.
  - Principais mudanças no agente:
    - `agent_local/capture/camera_stream.py` agora tenta automaticamente múltiplos backends (DEFAULT, MSMF, DSHOW, WINRT) e imprime diagnóstico; preferir DSHOW quando necessário.
    - `AGENT_USE_WEBCAM_ONLY`, `AGENT_INCLUDE_RAW_LANDMARKS`, `AGENT_FALLBACK_TO_SIMULATE` são as variáveis que controlam comportamento.
    - `agent_local/capture/mediapipe_processor.py` usa MediaPipe quando disponível; se não estiver disponível gerava uma simulação (agora instalamos mediapipe no venv 3.11).

- Frontend React (LiveMonitor)
  - Arquivo-chave: `frontend-react/src/components/LiveMonitorClean.tsx`.
  - Mudanças aplicadas:
    - Exibe badge 'SIMULADO' / 'REAIS' no overlay com base em `raw_landmarks` recebidos do backend.
    - Auto-switch para modo `server` quando dados ricos chegam do backend.
    - Adicionado checkbox `Mostrar preview local` que exibe o `video` local (preview) mesmo quando o overlay do servidor está ativo. O preview é local e NÃO envia frames para o servidor.
  - Para atualizar a versão servida por nginx (produção): `docker-compose build frontend_react && docker-compose up -d frontend_react`.
  - Para testar rápido em dev: entrar em `frontend-react/` e rodar `npm install` e `npm run dev`.

---

## 3) O que não vamos (ou não recomendamos) usar daqui pra frente

- Agent dentro de container Docker no Windows para captura de webcam.
  - Motivo: containers em Windows normalmente não têm acesso direto à câmera do host; passthrough de dispositivos é complexo e frágil. Para testes locais com webcam, preferimos rodar o agente no host (venv Python 3.11).

- Depender exclusivamente do backend MSMF do OpenCV.
  - Motivo: no Windows o backend MSMF mostrou erros recorrentes (-1072875772). Solução: tentar DSHOW (DirectShow) ou outros backends; o `camera_stream.py` já tenta múltiplos backends.

- Permanecer indefinidamente no modo simulação para testes finais
  - Motivo: a simulação é útil para desenvolvimento rápido e CI, porém para validar UX e precisão no dashboard precisamos de landmarks reais (MediaPipe). Mantemos a simulação como fallback opcional e reversível com `AGENT_FALLBACK_TO_SIMULATE=true`.

---

## 4) Arquivos alterados / pontos de atenção (para reverter rápido se necessário)

Principais arquivos modificados nesta iteração:
- `agent_local/capture/camera_stream.py`  — tenta múltiplos backends; novos prints de diagnóstico; comportamento de fallback controlado por env.
- `agent_local/capture/mediapipe_processor.py` — já existente; agora usamos MediaPipe no venv 3.11 e produz `raw_landmarks` completos.
- `agent_local/main.py` — entrada do agente (rodar conforme exemplo acima).
- `frontend-react/src/components/LiveMonitorClean.tsx` — badge SIMULADO/REAIS, preview local checkbox, auto-switch para modo server.
- `run_agent_ps.ps1` — conveniência para rodar agent localmente (pode ser mantido ou ajustado para o venv).

Reverter alterações (exemplo):
- `git checkout -- agent_local/capture/camera_stream.py`
- `git checkout -- frontend-react/src/components/LiveMonitorClean.tsx`

---

## 5) Comandos úteis de diagnóstico

- Teste OpenCV/DSHOW localmente (PowerShell):
```powershell
python - <<'PY'
import cv2
cap=cv2.VideoCapture(0, cv2.CAP_DSHOW)
print('Opened DSHOW:', cap.isOpened())
if cap.isOpened():
    ret,frame=cap.read()
    print('Read frame DSHOW:', bool(ret))
cap.release()
PY
```

- Checar o payload mais recente:
```powershell
Invoke-RestMethod -Uri 'http://localhost:8000/metrics/latest' -Headers @{ Authorization = 'Bearer confereai-token' } | ConvertTo-Json -Depth 6
```

- Inspecionar Redis (últimos itens em `metrics_buffer`):
```powershell
docker-compose exec redis redis-cli LRANGE metrics_buffer -5 -1
```

- Limpar buffer Redis (opcional):
```powershell
docker-compose exec redis redis-cli DEL metrics_buffer
```

---

## 6) Recomendações / próximos passos (curto prazo)

1. Usar este runbook como fonte única de instruções para rodar localmente até estabilizarmos o fluxo.
2. Se quiser precisão real, manter o fluxo com Python 3.11 + MediaPipe no venv (já criado como `.venv311` neste ambiente). Evitar tentar containerizar a captura de webcam no Windows.
3. Ajustes UX no frontend: se quiser, eu adiciono um pequeno painel mostrando o número de pontos em `raw_landmarks.pose` para você ver rapidamente quão "rico" é o payload.
4. Depois de estabilizar, podemos automatizar um script `start_local_env.ps1` que cria o venv (se não existir), instala (ou checa) dependências e inicia o agent com as variáveis apropriadas.

---

## 7) Notas finais / contato

Se você quiser, eu:
- gero um `start_local_env.ps1` que encapsula os passos de venv/instalação e start do agent;
- adiciono um badge visível no frontend que mostra `#pose_points: N` em tempo real;
- ou revert faço revert parcial das últimas mudanças (frontend ou agent) se preferir voltar ao estado anterior.

Se quiser que eu faça um desses itens agora, diga qual (ex.: "cria start_local_env", "adiciona contador de pontos no frontend", "reverte frontend").

---

Arquivo gerado automaticamente por ferramenta de apoio — se algo estiver confuso eu edito este documento com suas preferências.
