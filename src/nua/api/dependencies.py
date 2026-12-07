from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from dependency_injector.wiring import Provide, inject
from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from nua.root_container import RootContainer


@inject
async def get_session(
    session_maker: Annotated[async_sessionmaker[AsyncSession], Depends(Provide[RootContainer.session_maker])]
) -> AsyncIterator[AsyncSession]:
    async with session_maker() as session:
        yield session


async def get_device_id(x_device_id: Annotated[UUID, Header()]) -> UUID:
    return x_device_id


DeviceId = Annotated[UUID, Depends(get_device_id)]
DbSession = Annotated[AsyncSession, Depends(get_session)]
