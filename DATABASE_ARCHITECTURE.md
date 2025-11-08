# Arquitetura do Banco de Dados — ConfereAI (MVP)

Este documento descreve o modelo de dados atual usado no MVP ConfereAI, incluindo tabelas principais, tipos de dados, índices e fluxos de persistência. Destina-se a servir como referência rápida para a equipe (desenvolvedores, DBAs e product owners).

## Visão geral

- Banco relacional: PostgreSQL (container `db` no `docker-compose.yml`).
- Buffer/filas: Redis (lista `metrics_buffer`) usado para buffer temporário de métricas vindas do agente.
- Agregação: uma task Celery lê o buffer Redis, agrega métricas e persiste registros agregados no PostgreSQL (tabela `session_metrics`).

Observação: o sistema não armazena frames de vídeo (privacy by design). Apenas métricas numéricas e agregações são persistidas.

## Tabela principal: `session_metrics`

Propósito: armazenar um snapshot agregado (por sessão ou janela) das métricas coletadas por um agente/teacher, junto com um escore de engajamento e um sumário textual gerado pela integração de IA.

Esquema (SQLAlchemy):

```py
class SessionMetrics(Base):
    __tablename__ = 'session_metrics'

    id = Column(Integer, primary_key=True, index=True)
    teacher_id = Column(String(64), index=True, nullable=False)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    aggregated_json = Column(Text, nullable=False)
    engagement_score = Column(Float, nullable=True)
    summary_text = Column(Text, nullable=True)
```

Exemplo CREATE TABLE (Postgres):

```sql
CREATE TABLE public.session_metrics (
  id serial PRIMARY KEY,
  teacher_id varchar(64) NOT NULL,
  timestamp timestamptz NOT NULL DEFAULT now(),
  aggregated_json text NOT NULL,
  engagement_score double precision,
  summary_text text
);

CREATE INDEX idx_session_metrics_teacher_id ON public.session_metrics(teacher_id);
CREATE INDEX idx_session_metrics_timestamp ON public.session_metrics(timestamp DESC);
```

Notas sobre colunas:

- `id`: PK autonumérica.
- `teacher_id`: identificador do professor/dispositivo (string curta). Indexado para consultas por professor.
- `timestamp`: momento da agregação (UTC). Usado para ordenação e consultas de histórico.
- `aggregated_json`: JSON textual contendo a agregação detalhada das métricas (por exemplo, média, percentil, contagens, histogramas, eventualmente landmarks resumidos). Estrutura livre — o backend persiste o JSON gerado pela lógica de agregação.
- `engagement_score`: score numérico derivado por heurística/IA (0..1 ou 0..100 dependendo da normalização — no MVP é um float relativo). Nullable se não calculado.
- `summary_text`: texto sumarizado gerado pela integração IA (p.ex. "Aluno engajado: 78% — movimentos baixos"). Nullable.

## Fluxo de dados (resumido)

1. Agente (edge) captura métricas do vídeo, produz JSON com shape (teacher_id, timestamp, metrics:{...}).
2. Agente faz POST para `POST /metrics` no backend ou o backend recebe do agente; o backend empurra o JSON para a lista Redis `metrics_buffer` via `RPUSH`.
3. Um worker Celery (task `aggregate_metrics`) consome itens do `metrics_buffer`, realiza agregações por janela ou sessão, chama o serviço de IA para interpretar/score, e persiste um `SessionMetrics` no Postgres.
4. Endpoints HTTP (`/reports/latest`, `/reports/history`, etc.) consultam `session_metrics` para apresentar relatórios.

## Estrutura sugerida para `aggregated_json`

Exemplo (para padronizar e facilitar análises posteriores):

```json
{
  "window_start": "2025-11-07T20:00:00Z",
  "window_end": "2025-11-07T20:01:00Z",
  "samples": 60,
  "metrics": {
    "posture_score": { "avg": 0.82, "min": 0.4, "max": 0.98, "p90": 0.95 },
    "gesture_intensity": { "avg": 0.22, "p90": 0.5 },
    "movement_frequency": { "count": 15, "per_min": 15 }
  },
  "notes": {
    "detected_faces": 1
  }
}
```

Manter um modelo consistente para `aggregated_json` ajuda na análise e no futuro na criação de índices GIN/JSONB se necessário.

## Índices e otimizações

- Índice em `teacher_id` (consultas por professor).
- Índice em `timestamp` (ordenar/historizar). Em workloads de alta cardinalidade considerar `BRIN` para retenção por tempo.
- Se for necessário consultar valores dentro de `aggregated_json`, recomenda-se migrar o campo de `Text` para `JSONB` e criar índices GIN/JSONB para chaves usadas frequentemente (por exemplo, `metrics.posture_score.avg`).

## Retenção / Housekeeping

- Política sugerida (MVP): manter últimos 6–12 meses de `session_metrics` na base primária; mover agregações antigas para um storage frio se o volume crescer.
- Agendar job de purge/archive baseado em timestamp (p.ex. delete older than 365 days).

## Backups e recuperação

- Fazer backups regulares (pg_dump ou snapshot do volume do Postgres). Para produção, usar ferramenta de base com WAL archiving e backups incrementais.

## Migrações

- Atualmente o projeto cria tabelas via `Base.metadata.create_all()` no startup (arquivo `app/core/database.py`). Para evolução, recomendo adotar `alembic` para controle de versões do schema.

## Observações operacionais

- O Redis atua apenas como buffer temporário — não é fonte de verdade. Em casos de falha do worker, dados no Redis devem ser reprocessados com cuidado (evitar duplicação).
- A task de agregação deve ser idempotente ou adicionar mecanismos para detectar/processar duplicatas (ex.: deduplicação por evento id ou timestamp).
- Se a carga aumentar, separar leitura/escrita (read replicas), particionamento por teacher_id ou por tempo (range partitioning) pode ser considerado.

## Contatos / próximas ações

- Se a equipe concordar com o modelo, posso: (a) gerar o DDL completo com `JSONB` e índices GIN, (b) adicionar migration `alembic` scaffold, (c) implementar TTL/purge job.

---

Arquivo gerado automaticamente em: `DATABASE_ARCHITECTURE.md` — editar conforme feedback da equipe.
