"""Async database engine, session factory, and base model."""

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import String
from app.config import get_settings

settings = get_settings()

_engine_kwargs: dict = {"echo": settings.DEBUG}
if "sqlite" in settings.DATABASE_URL:
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    _engine_kwargs.update(pool_size=20, max_overflow=10, pool_pre_ping=True)

engine = create_async_engine(settings.DATABASE_URL, **_engine_kwargs)

async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


def _strip_geometry_for_sqlite():
    """SQLite dev mode cannot use SpatiaLite, so persist geometry as plain text."""
    if "sqlite" not in settings.DATABASE_URL:
        return

    try:
        from geoalchemy2 import Geometry

        for table in Base.metadata.tables.values():
            for column in table.columns:
                if isinstance(column.type, Geometry):
                    column.type = String(255)
                    column.nullable = True
    except Exception:
        pass


async def get_db() -> AsyncSession:
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    _strip_geometry_for_sqlite()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


__all__ = ["Base", "engine", "async_session", "get_db", "init_db"]

