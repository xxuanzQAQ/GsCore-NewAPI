"""用户自绑定的 NewAPI 令牌。"""

import asyncio
from typing import Optional

from sqlmodel import Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from gsuid_core.utils.database.base_models import BaseModel, with_session, with_read_session

_TABLE_LOCK = asyncio.Lock()
_TABLE_READY = False


async def ensure_bind_table() -> None:
    """兼容热重载：表还没被 create_all 建出来时补建一次。"""
    global _TABLE_READY
    if _TABLE_READY:
        return
    async with _TABLE_LOCK:
        if _TABLE_READY:
            return
        from gsuid_core.utils.database.base_models import engine

        async with engine.begin() as conn:
            await conn.run_sync(NewAPIBind.__table__.create, checkfirst=True)
        _TABLE_READY = True


class NewAPIBind(BaseModel, table=True):
    """把聊天用户和 NewAPI 系统访问令牌绑定起来。"""

    __table_args__ = {"extend_existing": True}

    newapi_uid: int = Field(title="NewAPI 用户 ID")
    token: str = Field(title="系统访问令牌")
    username: str = Field(default="", title="NewAPI 用户名")

    @classmethod
    @with_read_session
    async def get_bind(
        cls,
        session: AsyncSession,
        user_id: str,
        bot_id: str,
    ) -> Optional["NewAPIBind"]:
        stmt = select(cls).where(cls.user_id == user_id, cls.bot_id == bot_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    @classmethod
    @with_session
    async def upsert_bind(
        cls,
        session: AsyncSession,
        user_id: str,
        bot_id: str,
        newapi_uid: int,
        token: str,
        username: str,
    ) -> "NewAPIBind":
        stmt = select(cls).where(cls.user_id == user_id, cls.bot_id == bot_id)
        result = await session.execute(stmt)
        bind = result.scalar_one_or_none()
        if bind is None:
            bind = cls(
                user_id=user_id,
                bot_id=bot_id,
                newapi_uid=newapi_uid,
                token=token,
                username=username,
            )
        else:
            bind.newapi_uid = newapi_uid
            bind.token = token
            bind.username = username
        session.add(bind)
        return bind

    @classmethod
    @with_session
    async def delete_bind(cls, session: AsyncSession, user_id: str, bot_id: str) -> bool:
        stmt = select(cls).where(cls.user_id == user_id, cls.bot_id == bot_id)
        result = await session.execute(stmt)
        bind = result.scalar_one_or_none()
        if bind is None:
            return False
        await session.delete(bind)
        return True


__all__ = ["NewAPIBind", "ensure_bind_table"]
