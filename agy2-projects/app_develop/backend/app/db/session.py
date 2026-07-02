"""Database Connection and Session Orchestration.

Manages connection pool engines, session creators, and FastAPI dependency hooks.
"""

from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy 2.0 database models."""
    pass


# Create async engine for PostgreSQL connection
engine = create_async_engine(settings.DATABASE_URL, future=True, echo=False)

# Session factory for generating async db sessions
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency generator to retrieve an async database session.

    Yields:
        An instance of AsyncSession.
    """
    async with AsyncSessionLocal() as session:
        yield session
