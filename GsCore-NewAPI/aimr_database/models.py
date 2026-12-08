"""AiTokenRouter 的持久化模型：bot 级令牌绑定与会话级模型选择。

计费令牌挂在机器人账号（``bot_id`` + ``bot_self_id``）上：一个 bot 一把令牌。
默认只有绑定者本人的对话使用它计费；绑定者授权某个群后，该群成员也使用它。
模型选择只按会话保存，不改变计费令牌。
"""

from __future__ import annotations

from datetime import datetime

from sqlmodel import Field, SQLModel, col, delete, select
from sqlalchemy import Text, Column, UniqueConstraint
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from gsuid_core.server import on_core_start
from gsuid_core.utils.database import base_models
from gsuid_core.utils.database.base_models import (
    BaseBotIDModel,
    with_session,
    with_read_session,
)


@on_core_start(priority=5)
async def ensure_aimr_tables() -> None:
    """热重载不会重跑框架的 create_all，加载后补建缺失的表。"""
    async with base_models.engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)


def _now() -> datetime:
    return datetime.now()


class AiTokenBotBinding(BaseBotIDModel, table=True):
    """一个机器人账号绑定的令牌；每个 bot 账号只保留一把。"""

    __tablename__ = "aitokenbotbinding"  # type: ignore[assignment]
    __table_args__ = (
        UniqueConstraint("bot_id", "bot_self_id", name="ux_aimr_bot_binding"),
        {"extend_existing": True},
    )

    bot_self_id: str = Field(title="机器人账号", default="", max_length=191, index=True)
    bound_by: str = Field(title="绑定者", default="", max_length=191)
    fingerprint: str = Field(title="令牌指纹", default="", max_length=64, index=True)
    api_key_cipher: str = Field(title="令牌密文", sa_column=Column(Text, nullable=False))
    hint: str = Field(title="尾号", default="", max_length=32)
    default_model: str = Field(title="bot 默认模型", default="", max_length=191)
    created_at: datetime = Field(title="创建时间", default_factory=_now)
    updated_at: datetime = Field(title="更新时间", default_factory=_now)

    @classmethod
    @with_read_session
    async def get_for_bot(
        cls,
        session: AsyncSession,
        bot_id: str,
        bot_self_id: str,
    ) -> "AiTokenBotBinding | None":
        statement = select(cls).where(col(cls.bot_id) == bot_id).where(col(cls.bot_self_id) == bot_self_id)
        result = await session.execute(statement)
        return result.scalars().first()

    @classmethod
    @with_session
    async def upsert(
        cls,
        session: AsyncSession,
        *,
        bot_id: str,
        bot_self_id: str,
        bound_by: str,
        fingerprint: str,
        api_key_cipher: str,
        hint: str,
        default_model: str,
    ) -> "AiTokenBotBinding":
        """绑定或更新该 bot 的令牌，并把默认模型一起保存。"""
        statement = select(cls).where(col(cls.bot_id) == bot_id).where(col(cls.bot_self_id) == bot_self_id)
        row = (await session.execute(statement)).scalars().first()
        if row is None:
            row = cls(
                bot_id=bot_id,
                bot_self_id=bot_self_id,
                bound_by=bound_by,
                fingerprint=fingerprint,
                api_key_cipher=api_key_cipher,
                hint=hint,
                default_model=default_model,
            )
        else:
            row.bound_by = bound_by
            row.fingerprint = fingerprint
            row.api_key_cipher = api_key_cipher
            row.hint = hint
            row.default_model = default_model
            row.updated_at = _now()
        session.add(row)
        await session.flush()
        return row

    @classmethod
    @with_session
    async def delete_for_bot(
        cls,
        session: AsyncSession,
        bot_id: str,
        bot_self_id: str,
    ) -> bool:
        result = await session.execute(
            delete(cls).where(col(cls.bot_id) == bot_id).where(col(cls.bot_self_id) == bot_self_id)
        )
        return (result.rowcount if isinstance(result, CursorResult) else 0) > 0

    @classmethod
    @with_read_session
    async def list_all(cls, session: AsyncSession) -> list["AiTokenBotBinding"]:
        statement = select(cls).order_by(col(cls.bot_id).asc(), col(cls.bot_self_id).asc())
        result = await session.execute(statement)
        return list(result.scalars().all())


class AiTokenSessionModel(BaseBotIDModel, table=True):
    """会话级模型选择：群聊按群固定，私聊按人；计费始终用 bot 令牌。"""

    __tablename__ = "aitokensessionscope"  # type: ignore[assignment]
    __table_args__ = (
        UniqueConstraint("bot_id", "bot_self_id", "scope_id", name="ux_aimr_session_scope"),
        {"extend_existing": True},
    )

    bot_self_id: str = Field(title="机器人账号", default="", max_length=191, index=True)
    scope_id: str = Field(title="会话作用域", default="", max_length=191, index=True)
    model_name: str = Field(title="会话模型", default="", max_length=191)
    updated_at: datetime = Field(title="更新时间", default_factory=_now)

    @classmethod
    @with_read_session
    async def get_scope(
        cls,
        session: AsyncSession,
        bot_id: str,
        bot_self_id: str,
        scope: str,
    ) -> "AiTokenSessionModel | None":
        statement = (
            select(cls)
            .where(col(cls.bot_id) == bot_id)
            .where(col(cls.bot_self_id) == bot_self_id)
            .where(col(cls.scope_id) == scope)
        )
        result = await session.execute(statement)
        return result.scalars().first()

    @classmethod
    @with_session
    async def set_scope(
        cls,
        session: AsyncSession,
        *,
        bot_id: str,
        bot_self_id: str,
        scope: str,
        model_name: str,
    ) -> "AiTokenSessionModel":
        statement = (
            select(cls)
            .where(col(cls.bot_id) == bot_id)
            .where(col(cls.bot_self_id) == bot_self_id)
            .where(col(cls.scope_id) == scope)
        )
        row = (await session.execute(statement)).scalars().first()
        if row is None:
            row = cls(
                bot_id=bot_id,
                bot_self_id=bot_self_id,
                scope_id=scope,
                model_name=model_name,
            )
        else:
            row.model_name = model_name
            row.updated_at = _now()
        session.add(row)
        await session.flush()
        return row

    @classmethod
    @with_session
    async def delete_scope(
        cls,
        session: AsyncSession,
        bot_id: str,
        bot_self_id: str,
        scope: str,
    ) -> bool:
        result = await session.execute(
            delete(cls)
            .where(col(cls.bot_id) == bot_id)
            .where(col(cls.bot_self_id) == bot_self_id)
            .where(col(cls.scope_id) == scope)
        )
        return (result.rowcount if isinstance(result, CursorResult) else 0) > 0

    @classmethod
    @with_session
    async def delete_for_bot(
        cls,
        session: AsyncSession,
        bot_id: str,
        bot_self_id: str,
    ) -> int:
        result = await session.execute(
            delete(cls).where(col(cls.bot_id) == bot_id).where(col(cls.bot_self_id) == bot_self_id)
        )
        return result.rowcount if isinstance(result, CursorResult) else 0


class AiTokenGroupGrant(BaseBotIDModel, table=True):
    """群聊授权：绑定者允许某个群的所有成员使用该 bot 令牌计费。"""

    __tablename__ = "aitokengroupgrant"  # type: ignore[assignment]
    __table_args__ = (
        UniqueConstraint("bot_id", "bot_self_id", "scope_id", name="ux_aimr_group_grant"),
        {"extend_existing": True},
    )

    bot_self_id: str = Field(title="机器人账号", default="", max_length=191, index=True)
    scope_id: str = Field(title="群聊作用域", default="", max_length=191, index=True)
    authorized_by: str = Field(title="授权者", default="", max_length=191)
    created_at: datetime = Field(title="创建时间", default_factory=_now)
    updated_at: datetime = Field(title="更新时间", default_factory=_now)

    @classmethod
    @with_read_session
    async def get_scope(
        cls,
        session: AsyncSession,
        bot_id: str,
        bot_self_id: str,
        scope: str,
    ) -> "AiTokenGroupGrant | None":
        statement = (
            select(cls)
            .where(col(cls.bot_id) == bot_id)
            .where(col(cls.bot_self_id) == bot_self_id)
            .where(col(cls.scope_id) == scope)
        )
        result = await session.execute(statement)
        return result.scalars().first()

    @classmethod
    @with_session
    async def upsert(
        cls,
        session: AsyncSession,
        *,
        bot_id: str,
        bot_self_id: str,
        scope: str,
        authorized_by: str,
    ) -> "AiTokenGroupGrant":
        statement = (
            select(cls)
            .where(col(cls.bot_id) == bot_id)
            .where(col(cls.bot_self_id) == bot_self_id)
            .where(col(cls.scope_id) == scope)
        )
        row = (await session.execute(statement)).scalars().first()
        if row is None:
            row = cls(
                bot_id=bot_id,
                bot_self_id=bot_self_id,
                scope_id=scope,
                authorized_by=authorized_by,
            )
        else:
            row.authorized_by = authorized_by
            row.updated_at = _now()
        session.add(row)
        await session.flush()
        return row

    @classmethod
    @with_session
    async def delete_scope(
        cls,
        session: AsyncSession,
        bot_id: str,
        bot_self_id: str,
        scope: str,
    ) -> bool:
        result = await session.execute(
            delete(cls)
            .where(col(cls.bot_id) == bot_id)
            .where(col(cls.bot_self_id) == bot_self_id)
            .where(col(cls.scope_id) == scope)
        )
        return (result.rowcount if isinstance(result, CursorResult) else 0) > 0

    @classmethod
    @with_session
    async def delete_for_bot(
        cls,
        session: AsyncSession,
        bot_id: str,
        bot_self_id: str,
    ) -> int:
        result = await session.execute(
            delete(cls).where(col(cls.bot_id) == bot_id).where(col(cls.bot_self_id) == bot_self_id)
        )
        return result.rowcount if isinstance(result, CursorResult) else 0


__all__ = [
    "AiTokenBotBinding",
    "AiTokenGroupGrant",
    "AiTokenSessionModel",
    "ensure_aimr_tables",
]
