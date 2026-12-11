from contextlib import contextmanager

# sqlalchemy
import sqlalchemy as sa
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# core
from app.core.config import get_settings

# type
from typing import AsyncGenerator, Generator


settings = get_settings()


engine = create_async_engine(
    settings.database_url,
    connect_args={"timeout": settings.db_connect_timeout}, # asyncpg 인자이름
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session

# 동기 엔진 및 세션(Celery 백그라운드 워커)
sync_engine= sa.create_engine(
    settings.database_sync_url,
    pool_pre_ping=True,
    connect_args={"connect_timeout": settings.db_connect_timeout}, # psycopg(libpq) 옵션이름
)

SyncSessionLocal = sessionmaker(
    bind=sync_engine,
    expire_on_commit=False,
)

@contextmanager
def get_sync_db() -> Generator[Session, None, None]:
    db = SyncSessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()