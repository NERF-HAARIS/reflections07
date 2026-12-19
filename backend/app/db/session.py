from collections.abc import AsyncGenerator
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", ""}


def build_async_db_url_and_connect_args(
    raw_url: str,
    environment: str = "development",
) -> tuple[str, dict]:
    """Normalize DATABASE_URL for asyncpg and configure SSL for non-local hosts.

    Strips sslmode and channel_binding query parameters that asyncpg rejects,
    ensures the postgresql+asyncpg:// scheme, and enables SSL for remote hosts (Neon).
    Uses full verification (ssl=True) in production and PostgreSQL sslmode=require
    semantics in local development so host clock skew does not block Neon TLS.
    """
    normalized = raw_url.strip()
    if normalized.startswith("postgres://"):
        normalized = "postgresql+asyncpg://" + normalized[len("postgres://") :]
    elif normalized.startswith("postgresql://"):
        normalized = "postgresql+asyncpg://" + normalized[len("postgresql://") :]
    elif normalized.startswith("postgresql+psycopg2://"):
        normalized = "postgresql+asyncpg://" + normalized[len("postgresql+psycopg2://") :]

    parsed = urlparse(normalized)
    filtered_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in {"sslmode", "channel_binding"}
    ]
    clean_url = urlunparse(parsed._replace(query=urlencode(filtered_query)))

    hostname = (parsed.hostname or "").lower()
    connect_args: dict = {}
    if hostname not in _LOCAL_HOSTS:
        connect_args["ssl"] = True if environment == "production" else "require"

    return clean_url, connect_args


def _create_engine() -> AsyncEngine:
    settings = get_settings()
    async_url, connect_args = build_async_db_url_and_connect_args(
        settings.DATABASE_URL,
        environment=settings.ENVIRONMENT,
    )
    return create_async_engine(
        async_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_recycle=240,
        echo=False,
    )


engine: AsyncEngine = _create_engine()

async_session_maker = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session for FastAPI request dependencies."""
    async with async_session_maker() as session:
        yield session
