# ConfereAI — Runbook: Start From Zero (etapas)

Data: 2025-11-09

Objetivo: passos claros e numerados para você iniciar o sistema do zero, com as melhorias que implementamos (agent host com MediaPipe, frontend que mostra badge SIMULADO/REAIS), removendo abordagens não recomendadas (agent em container no Windows para webcam).

Instruções: cada etapa é um checklist. Marque cada item conforme for completando. Siga a ordem (1 → N). Use PowerShell no Windows.

---

## Etapa 1 — Preparar o repositório

- [ ] 1.1. Abrir o diretório do projeto

```powershell
cd "C:\Users\lucas\Documents\confereai-proto\confereai"
```

- [ ] 1.2. Confirmar branch/estado Git

```powershell
git status
git pull --rebase origin master
```

- [ ] 1.3. Verificar arquivos essenciais presentes: `docker-compose.yml`, `agent_local/`, `frontend-react/`, `agent_local/requirements.txt`, `run_agent_ps.ps1`.

---

## Etapa 2 — Provisionar infra backend (Docker)

Recomendado: rodar serviços de backend via docker-compose. Isso irá subir FastAPI, Postgres, Redis, Celery worker e scheduler.

- [ ] 2.1. Construir e subir serviços essenciais

```powershell
docker-compose up -d db redis backend worker scheduler
```

- [ ] 2.2. Verificar se serviços estão rodando

```powershell
docker-compose ps
# Verificar logs se necessário
docker-compose logs -f backend
```

- [ ] 2.3. Testar endpoint básico do backend

```powershell
Invoke-RestMethod -Uri 'http://localhost:8000/health' | ConvertTo-Json
```

---

## Etapa 3 — Preparar o ambiente do agente (host, Windows)

Importante: no Windows, rodar o agente dentro de container costuma falhar para acessar a webcam. Recomendamos rodar no host usando Python 3.11.

- [ ] 3.1. Instalar/confirmar Python 3.11 (se ainda não existir)

```powershell
# instalar via winget (somente se necessário)
winget install --id Python.Python.3.11 -e --source winget
```

- [ ] 3.2. Criar/ativar venv recomendado `.venv311`

```powershell
py -3.11 -m venv .venv311
# ativar
.\.venv311\Scripts\Activate.ps1
```

- [ ] 3.3. Instalar dependências do agente (dentro do venv)

```powershell
pip install --upgrade pip
pip install -r agent_local/requirements.txt mediapipe
```

- [ ] 3.4. Verificar MediaPipe e OpenCV

```powershell
python - <<'PY'
import sys
import mediapipe as mp
import cv2
print('python', sys.version.split()[0])
print('mediapipe', mp.__version__)
print('cv2', cv2.__version__)
cap=cv2.VideoCapture(0, cv2.CAP_DSHOW)
print('cap opened:', cap.isOpened())
if cap.isOpened():
    ret,_ = cap.read()
    print('read frame:', bool(ret))
    cap.release()
PY
```

Se `cap.isOpened()` ou `read frame` falhar, veja a seção de Troubleshooting (Etapa 9).

---

## Etapa 4 — Configurar variáveis de ambiente para o agente

- [ ] 4.1. Definir variáveis (exemplo para PowerShell)

```powershell
$env:API_URL='http://localhost:8000'
$env:API_TOKEN='confereai-token'
$env:TEACHER_ID='TCH001'
$env:AGENT_INCLUDE_RAW_LANDMARKS='true'
$env:AGENT_USE_WEBCAM_ONLY='true'
$env:AGENT_FALLBACK_TO_SIMULATE='false'
```

- [ ] 4.2. (Opcional) ajustar `AGENT_FALLBACK_TO_SIMULATE=true` para permitir simulação se a câmera falhar — não recomendado para testes finais.

---

## Etapa 5 — Iniciar o agente localmente (host)

- [ ] 5.1. Rodar o agente interativamente no venv (importante: rodar em foreground para manter acesso à câmera)

```powershell
# assumindo venv ativado ou apontando para o python do venv
& ".\.venv311\Scripts\python.exe" -u agent_local/main.py
```

- [ ] 5.2. Monitorar logs do agente (no mesmo terminal) e confirmar que o agente abriu a câmera e está enviando métricas

Procure mensagens tipo: "capture: tried backend=DSHOW opened=True read_ok=True" e requests POST para `/metrics`.

---

## Etapa 6 — Frontend: dev ou produção

Você pode rodar o frontend em dev (vite) ou usar o container nginx se preferir a versão construída.

- [ ] 6.1. Rodar em desenvolvimento (rápido, facilita iterações)

```powershell
cd frontend-react
npm install
npm run dev
# abrir http://localhost:3000
```

- [ ] 6.2. Ou build + rodar container (produção)

```powershell
cd "C:\Users\lucas\Documents\confereai-proto\confereai"
docker-compose build frontend_react
docker-compose up -d frontend_react
```

- [ ] 6.3. No frontend (LiveMonitor) verificar:
  - badge SIMULADO/REAIS
  - possibilidade de "Mostrar preview local" (checkbox) para ver o stream local
  - overlay desenhando linhas de pose quando `raw_landmarks` chega

---

## Etapa 7 — Verificações rápidas / smoke tests

- [ ] 7.1. Consultar payload mais recente do backend

```powershell
Invoke-RestMethod -Uri 'http://localhost:8000/metrics/latest' -Headers @{ Authorization = 'Bearer confereai-token' } | ConvertTo-Json -Depth 6
```

Procure por: `raw_landmarks` (pose/hands/face) e ausência de `"simulated": true`.

- [ ] 7.2. Conferir Redis buffer (últimos itens)

```powershell
docker-compose exec redis redis-cli LRANGE metrics_buffer -5 -1
```

- [ ] 7.3. Conferir agregação e persistência (Postgres / `session_metrics`)

Verificar os logs do `worker`/`scheduler` e checar a tabela `session_metrics` no Postgres.

---

## Etapa 8 — Limpeza opcional

- [ ] 8.1. Limpar buffer Redis (se quiser descartar dados simulados antigos)

> Atenção: comando destrutivo — remove todo buffer `metrics_buffer`.

```powershell
docker-compose exec redis redis-cli DEL metrics_buffer
```

---

## Etapa 9 — Troubleshooting rápido (erros comuns)

- Problema: OpenCV MSMF `OnReadSample error -1072875772`.
  - Ação: usar DirectShow (DSHOW) explicitamente ou deixar o `camera_stream.py` tentar múltiplos backends. Teste:

```powershell
python - <<'PY'
import cv2
cap=cv2.VideoCapture(0, cv2.CAP_DSHOW)
print('DSHOW opened', cap.isOpened())
ret,_ = cap.read() if cap.isOpened() else (False, None)
print('DSHOW read', bool(ret))
cap.release()
PY
```

- Problema: `pip install mediapipe` falha no Python 3.13.
  - Ação: usar Python 3.11 (recomendado). Instale via winget e crie `.venv311`.

- Problema: agente em container não acessa a webcam no Windows.
  - Ação: não usar container para o agente; rodar no host (venv) em foreground.

- Problema: backend retorna 401 ao postar `/metrics`.
  - Ação: verificar `API_TOKEN` e enviar cabeçalho: `Authorization: Bearer <token>`.

---

## Etapa 10 — Próximos passos e melhorias opcionais

- [ ] 10.1. Criar `start_local_env.ps1` para automatizar criação de venv, checagem de deps e start do agente.
- [ ] 10.2. Adicionar contador de pontos em `LiveMonitorClean.tsx` (UX).
- [ ] 10.3. Criar script de limpeza seletiva no Redis que preserve X minutos e delete o resto.

---

## Anotações finais

- Recomendação fixa: em Windows, execute o agente no host (venv Python 3.11) para garantir acesso confiável à webcam.
- A simulação é útil para CI e desenvolvimento sem câmera, mas para validar UX e precisão use `AGENT_USE_WEBCAM_ONLY=true` e `AGENT_FALLBACK_TO_SIMULATE=false`.

Se quiser que eu gere o `start_local_env.ps1` agora (automático), ou que eu já aplique o contador de pontos no frontend, diga qual e eu faço em seguida.
