"""FastAPI app: inicialização e inclusão de routers"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .api import metrics, reports
from .api import live

app = FastAPI(title='ConfereAI Backend (MVP)')

# CORS (permitir comunicação com agent local em rede local)
app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_methods=['*'],
    allow_headers=['*'],
)

app.include_router(metrics.router, prefix='')
app.include_router(reports.router, prefix='')
app.include_router(live.router, prefix='')


@app.on_event('startup')
def on_startup():
    """Ação de startup para o app: garantir que as tabelas do DB existam.

    Isso ajuda nos testes em container onde o Postgres pode demorar a subir.
    """
    try:
        from .core.database import init_db
        init_db()
    except Exception:
        # Não falhar o startup por completo se o DB não estiver pronto; os testes
        # também tentam criar as tabelas com retries.
        pass


@app.get('/')
def root():
    return {'message': 'ConfereAI backend running'}
