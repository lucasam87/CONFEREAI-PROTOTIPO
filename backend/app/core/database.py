"""Setup SQLAlchemy (síncrono) para MVP"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from .config import DATABASE_URL

# Usar conexões síncronas simples; Celery fará a persistência
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Cria tabelas se necessário (MVP simplificado)
def init_db():
    # Import all models so that they're registered on the Base.metadata
    try:
        # Import here to avoid circular imports at module import time
        import app.models.session_metrics  # noqa: F401
    except Exception:
        pass
    Base.metadata.create_all(bind=engine)
