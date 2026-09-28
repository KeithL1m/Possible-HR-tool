from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool, StaticPool

from app.core.config import settings

# sqlite+aiosqlite is used in tests (see app/tests/conftest.py); it needs a shared
# in-memory connection pool since each new connection otherwise gets a blank DB.
#
# For asyncpg, disable its client-side prepared-statement cache: it's keyed by
# type OID, and our tests repeatedly drop/recreate Postgres ENUM types across a
# pooled connection, which invalidates that cache and breaks the connection.
# This setting is also required if the app ever sits behind pgbouncer in
# transaction-pooling mode, so it's a sane default beyond just tests.
if settings.database_url.startswith("sqlite"):
    _engine_kwargs = {"poolclass": StaticPool, "connect_args": {"check_same_thread": False}}
elif "asyncpg" in settings.database_url:
    _engine_kwargs = {"connect_args": {"statement_cache_size": 0}, "poolclass": NullPool}
else:
    _engine_kwargs = {}
engine = create_async_engine(settings.database_url, echo=False, **_engine_kwargs)
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
