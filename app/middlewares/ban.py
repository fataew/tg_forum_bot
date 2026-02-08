from __future__ import annotations

from typing import Callable, Awaitable, Any
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repo import Repo
from app.utils.time import fmt_dt


class BanMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict], Awaitable[Any]],
        event: TelegramObject,
        data: dict,
    ):
        session: AsyncSession = data["session"]
        repo: Repo = data["repo"]
        u = data.get("event_from_user")
        if not u:
            return await handler(event, data)

        ban = await repo.get_active_ban(u.id)
        if not ban:
            return await handler(event, data)

        until = "Навсегда" if ban.ends_at is None else fmt_dt(ban.ends_at)
        text = f"🚫 Вы заблокированы\nПричина: {ban.reason}\nДо: {until}"

        if isinstance(event, CallbackQuery):
            await event.answer("🚫 Вы заблокированы", show_alert=True)
            if event.message:
                await event.message.answer(text)
            return None

        if isinstance(event, Message):
            await event.answer(text)
            return None

        return None
