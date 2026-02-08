from __future__ import annotations

from typing import Callable, Awaitable, Any
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repo import Repo


class UserMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict], Awaitable[Any]],
        event: TelegramObject,
        data: dict,
    ):
        session: AsyncSession = data["session"]
        repo = Repo(session)
        data["repo"] = repo

        u = data.get("event_from_user")
        if u:
            name = (u.full_name or "").strip() or (u.first_name or "User")
            await repo.upsert_user(tg_id=u.id, username=u.username, name=name)
            await session.commit()

        return await handler(event, data)
