import os
from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from nua.api import dependencies
from nua.app import create_app
from nua.db import Base, session as db_session

TEST_DATABASE_URL = os.getenv('TEST_DATABASE_URL', 'postgresql+asyncpg://nua:nua@localhost:5432/nua')


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    engine = db_session.create_engine(TEST_DATABASE_URL)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_maker = db_session.create_session_maker(engine)
    app = create_app(engine=engine, cors_origins=['*'])

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with session_maker() as session:
            yield session

    app.dependency_overrides[dependencies.get_session] = override_session

    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as http:
        yield http

    await engine.dispose()


@pytest.fixture
def device_headers() -> dict[str, str]:
    return {'X-Device-Id': str(uuid4())}
